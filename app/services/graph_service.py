from app.repositories.neo4j_repository import Neo4jRepository


class GraphService:
    def __init__(self, repository: Neo4jRepository):
        self.repository = repository

    def create_node(self, payload):
        return self.repository.create_node(payload.labels, payload.properties)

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
