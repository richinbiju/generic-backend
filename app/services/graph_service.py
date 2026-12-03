from app.repositories.neo4j_repository import Neo4jRepository
from app.validation.domain_rules import validate_hierarchy
from app.core.errors import APIError


class GraphService:
    def __init__(self, repository: Neo4jRepository):
        self.repository = repository

    def create_node(self, payload):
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
