from app.repositories.neo4j_repository import Neo4jRepository
from app.validation.domain_rules import validate_hierarchy
from app.core.errors import APIError
from app.validation.domain_rules import validate_hierarchy, validate_labels, validate_required_properties, validate_relationship_endpoints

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
        if payload.parent_id and payload.relationship_type:
            physical_rels = ['HAS_SITE', 'HAS_FACILITY', 'HAS_SUBASSET', 'CONTAINS']
            with self.repository.driver.session(database=self.repository.database) as session:
                result = session.run(
                    "MATCH (p)-[r]->(c {id: $child_id}) "
                    "WHERE type(r) IN $physical_rels "
                    "RETURN count(r) AS count",
                    child_id=payload.properties.get("id"),
                    physical_rels=physical_rels
                ).single()
                if result["count"] > 0:
                    raise APIError(
                        400, 
                        "multiple_parents", 
                        f"Node already has a physical parent."
                    )

        # 2. Validate Hierarchy
        if payload.parent_id and payload.relationship_type:
            try:
                parent_node = self.repository.get_node(payload.parent_id)
            except APIError:
                raise APIError(404, "parent_not_found", f"Parent node '{payload.parent_id}' not found")
            
            parent_labels = parent_node["labels"]
            validate_hierarchy(parent_labels, payload.relationship_type, payload.labels)

        return self.repository.create_node(
            payload.labels, 
            payload.properties,
            payload.parent_id,
            payload.relationship_type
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
        physical_rels = ['HAS_SITE', 'HAS_FACILITY', 'HAS_SUBASSET', 'CONTAINS']
        if payload.type in physical_rels:
            with self.repository.driver.session(database=self.repository.database) as session:
                result = session.run(
                    "MATCH (p)-[r]->(c {id: $child_id}) "
                    "WHERE type(r) IN $physical_rels "
                    "RETURN count(r) AS count",
                    child_id=payload.target_id,
                    physical_rels=physical_rels
                ).single()
                if result["count"] > 0:
                    raise APIError(
                        400, 
                        "multiple_parents", 
                        f"Node '{payload.target_id}' already has a physical parent."
                    )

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
        # Convert Pydantic models to dictionaries for the repository
        nodes_data = [
            {"id": n.id, "labels": n.labels, "properties": n.properties} 
            for n in payload.nodes
        ]
        rels_data = [
            {"type": r.type, "source_id": r.source_id, "target_id": r.target_id, "properties": r.properties} 
            for r in payload.relationships
        ]
        
        # Note: Bulk import bypasses validation for speed. 
        # Assume the input JSON has been pre-validated.
        return self.repository.bulk_import(nodes_data, rels_data)