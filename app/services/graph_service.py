from app.repositories.neo4j_repository import Neo4jRepository
from app.validation.domain_rules import (
    validate_hierarchy, validate_labels, validate_required_properties,
    validate_relationship_endpoints, validate_hierarchy_type,
)
from app.validation.validators import validate_identifier
from app.core.errors import APIError

# Relationship types that participate in the hierarchy (parent→child) rules
# Only relationships that participate in the physical/functional/network hierarchy.
# Structural relationships (HAS_PROPERTY, HAS_PARAMETER, HAS_PORT) do NOT require a hierarchy_type.
_HIERARCHY_REL_TYPES = {
    "HAS_SITE", "HAS_NETWORK", "HAS_FACILITY", "CONTAINS", "HAS_SUBASSET",
}

class GraphService:
    def __init__(self, repository: Neo4jRepository):
        self.repository = repository

    def create_node(self, payload):
        validate_labels(payload.labels)
        validate_required_properties(payload.labels, payload.properties)

        if "tag_id" in payload.properties:
            tag_id = payload.properties["tag_id"]
            with self.repository.driver.session(database=self.repository.database) as session:
                result = session.run(
                    "MATCH (n) WHERE n.tag_id = $tag_id RETURN count(n) AS count", 
                    tag_id=tag_id
                ).single()
                if result["count"] > 0:
                    raise APIError(400, "duplicate_tag_id", f"Tag ID '{tag_id}' already exists.")

        # 1. Enforce Facility Label Requirement
        physical_types = ["Equipment", "Well", "Pipeline", "System", "Area"]
        has_physical_type = any(label in payload.labels for label in physical_types)
        has_facility = "Facility" in payload.labels

        if has_physical_type and not has_facility:
            raise APIError(
                400, 
                "missing_facility_label", 
                "Physical assets (Equipment, Well, etc.) must include the 'Facility' label."
            )

        # 1.5 Enforce Single Parent Rule (Node Creation)
        # Validate hierarchy_type if provided
        if payload.relationship_type:
            if not payload.hierarchy_type:
                raise APIError(400, "missing_hierarchy_type",
                            "hierarchy_type is required when relationship_type is provided.")
            validate_hierarchy_type(payload.relationship_type, payload.hierarchy_type)

        # 2. Validate Hierarchy
        if payload.parent_id and payload.relationship_type:
            try:
                parent_node = self.repository.get_node(payload.parent_id)
            except APIError:
                raise APIError(404, "parent_not_found", f"Parent node '{payload.parent_id}' not found")
            
            parent_labels = parent_node["labels"]
            validate_hierarchy(parent_labels, payload.relationship_type, payload.labels, payload.hierarchy_type,)

        return self.repository.create_node(
            payload.labels, 
            payload.properties,
            payload.parent_id,
            payload.relationship_type,
            payload.hierarchy_type,
        )


    def get_node(self, node_id):
        return self.repository.get_node(node_id)

    def list_nodes(self, limit, offset):
        return self.repository.list_nodes(limit, offset)

    def patch_node(self, node_id, payload):
        return self.repository.patch_node(node_id, payload.properties)

    def delete_node(self, node_id):
        return self.repository.delete_node(node_id)

    def create_relationship(self, payload):
        # 1. Fetch source and target nodes
        try:
            source_node = self.repository.get_node(payload.source_id)
            target_node = self.repository.get_node(payload.target_id)
        except APIError:
            raise APIError(404, "endpoint_not_found", "Source or target node not found")

        # 1.5 Enforce Single Parent Rule (Relationship Creation)
        # Enforce Single Parent per hierarchy_type (Relationship Creation)
        # 1.5 Hierarchy-type validation + single-parent enforcement
        h_type = payload.properties.get("hierarchy_type")

        if payload.type in _HIERARCHY_REL_TYPES:
            # Hierarchy relationships MUST declare a hierarchy_type
            if h_type is None:
                raise APIError(
                    400, "missing_hierarchy_type",
                    f"Relationship type '{payload.type}' requires a 'hierarchy_type' property.",
                )
            validate_hierarchy_type(payload.type, h_type)

            validate_hierarchy(source_node["labels"], payload.type, target_node["labels"], h_type)

            # Single-parent check per (child, hierarchy_type)
            with self.repository.driver.session(database=self.repository.database) as session:
                result = session.run(
                    "MATCH (p)-[r]->(c {id: $child_id}) "
                    "WHERE r.hierarchy_type = $h_type "
                    "RETURN count(r) AS count",
                    child_id=payload.target_id,
                    h_type=h_type,
                ).single()
                if result["count"] > 0:
                    raise APIError(
                        400, "multiple_parents",
                        f"Node already has a '{h_type}' parent.",
                    )
        else:
            # Non-hierarchy rel types: hierarchy_type is optional, but if given it must
            # be valid for this rel type (validate_hierarchy_type allows [] for these,
            # so any supplied value correctly fails).
            if h_type is not None:
                validate_hierarchy_type(payload.type, h_type)

        # 2. Validate endpoint rules
        validate_relationship_endpoints(source_node, target_node, payload.type)

        # 3. Proceed with creation
        return self.repository.create_relationship(
            payload.type, payload.source_id, payload.target_id, payload.properties
        )

    def get_relationship(self, rel_id):
        return self.repository.get_relationship(rel_id)

    def list_relationships(self, node_id, direction, limit, offset):
        return self.repository.list_relationships(node_id, direction, limit, offset)

    def patch_relationship(self, rel_id, payload):
        return self.repository.patch_relationship(rel_id, payload.properties)

    def delete_relationship(self, rel_id):
        return self.repository.delete_relationship(rel_id)

    # bulk import
    def bulk_import(self, payload):
        # 1. Validate nodes (labels + required properties) before insert
        for node in payload.nodes:
            validate_labels(node.labels)
            validate_required_properties(node.labels, node.properties)

        # 2. Validate relationships against domain rules before insert
        #    We resolve endpoint labels by looking them up in the same payload first
        #    (cheap), and fall back to the DB for endpoints not in this batch.
        node_by_id = {n.id: {"labels": n.labels, "properties": n.properties} for n in payload.nodes}

        for rel in payload.relationships:
            # Identifier-level validation
            validate_identifier(rel.type, "relationship type")

            h_type = rel.properties.get("hierarchy_type")

            # Hierarchy-type validation if provided
            # Hierarchy relationships MUST declare a hierarchy_type
            if rel.type in _HIERARCHY_REL_TYPES:
                if h_type is None:
                    raise APIError(
                        400, "missing_hierarchy_type",
                        f"Relationship type '{rel.type}' requires a 'hierarchy_type' property.",
                    )
                validate_hierarchy_type(rel.type, h_type)
            elif h_type is not None:
                # Non-hierarchy rel types: if provided, it must be valid for this type
                validate_hierarchy_type(rel.type, h_type)

            # Fetch endpoints (prefer in-payload, else DB)
            source_node = node_by_id.get(rel.source_id)
            if source_node is None:
                source_node = self.repository.get_node(rel.source_id)
            target_node = node_by_id.get(rel.target_id)
            if target_node is None:
                target_node = self.repository.get_node(rel.target_id)

            # Domain endpoint rules (DEPICTS, CONNECTED_TO, etc.)
            validate_relationship_endpoints(source_node, target_node, rel.type)

            # Hierarchy structure rule, if this relationship is a hierarchy link
            if rel.type in _HIERARCHY_REL_TYPES:
                validate_hierarchy(source_node["labels"], rel.type, target_node["labels"], h_type)

        # 3. Hand off to repository (bulk writer)
        nodes_data = [
            {"id": n.id, "labels": n.labels, "properties": n.properties}
            for n in payload.nodes
        ]
        rels_data = [
            {"type": r.type, "source_id": r.source_id, "target_id": r.target_id,
             "properties": r.properties}
            for r in payload.relationships
        ]
        return self.repository.bulk_import(nodes_data, rels_data)
    
    def get_full_graph(self):
        return self.repository.get_full_graph()

    def get_subgraph(self, node_id, payload):
        return self.repository.get_subgraph(
            node_id,
            payload.relationship_type,
            payload.depth,
            payload.direction,
        )