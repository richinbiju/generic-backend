from uuid import uuid4
from neo4j import Driver
from neo4j.exceptions import ConstraintError

from app.core.config import settings
from app.core.errors import APIError


class Neo4jRepository:
    def __init__(self, driver: Driver):
        self.driver = driver
        self.database = settings.neo4j_database

    @staticmethod
    def _node_dict(node):
        return {
            "id": node["id"],
            "labels": sorted(list(node.labels - {"GraphNode"})),
            "properties": {key: value for key, value in dict(node).items() if key != "id"},
        }

    @staticmethod
    def _relationship_dict(rel, source, target):
        return {
            "id": rel["id"],
            "type": rel.type,
            "source_id": source["id"],
            "target_id": target["id"],
            "properties": {key: value for key, value in dict(rel).items() if key != "id"},
        }

    def ensure_constraints(self):
        with self.driver.session(database=self.database) as session:
            session.run(
                "CREATE CONSTRAINT graph_node_id IF NOT EXISTS "
                "FOR (n:GraphNode) REQUIRE n.id IS UNIQUE"
            ).consume()

    def create_node(self, labels: list[str], properties: dict, parent_id: str = None, relationship_type: str = None):
        node_id = properties.pop("id", None)
        if not node_id:
            raise APIError(400, "missing_id", "An 'id' must be provided in properties")
        
        label_clause = ":".join(f"`{label}`" for label in ["GraphNode", *labels])
        props = {**properties, "id": node_id}

        try:
            with self.driver.session(database=self.database) as session:
                if parent_id and relationship_type:
                    # Parent is source, new node is target
                    query = (
                        "MATCH (p:GraphNode {id: $parent_id}) "
                        f"CREATE (p)-[r:`{relationship_type}`]->(n:{label_clause}) "
                        "SET n = $props, r.id = randomUUID() "
                        "RETURN n"
                    )
                    record = session.execute_write(
                        lambda tx: tx.run(query, parent_id=parent_id, props=props).single()
                    )
                    if not record:
                        raise APIError(404, "parent_not_found", f"Parent node '{parent_id}' not found")
                else:
                    # Standard creation (no parent)
                    query = f"CREATE (n:{label_clause}) SET n = $props RETURN n"
                    record = session.execute_write(
                        lambda tx: tx.run(query, props=props).single()
                    )
        except ConstraintError:
            raise APIError(409, "duplicate_node_id", "A node with this ID already exists")
            
        return self._node_dict(record["n"])

    def get_node(self, node_id: str):
        with self.driver.session(database=self.database) as session:
            record = session.run(
                "MATCH (n:GraphNode {id: $id}) RETURN n", id=node_id
            ).single() 
        if not record:
            raise APIError(404, "node_not_found", f"Node '{node_id}' was not found")
        return self._node_dict(record["n"])

    def list_nodes(self, limit: int, offset: int):
        with self.driver.session(database=self.database) as session:
            records = session.run(
                "MATCH (n:GraphNode) RETURN n ORDER BY n.id SKIP $offset LIMIT $limit",
                offset=offset, limit=limit,
            )
            return [self._node_dict(r["n"]) for r in records]

    def patch_node(self, node_id: str, properties: dict):
        with self.driver.session(database=self.database) as session:
            record = session.execute_write(
                lambda tx: tx.run(
                    "MATCH (n:GraphNode {id: $id}) SET n += $properties RETURN n",
                    id=node_id, properties=properties,
                ).single()
            )
        if not record:
            raise APIError(404, "node_not_found", f"Node '{node_id}' was not found")
        return self._node_dict(record["n"])

    def delete_node(self, node_id: str):
        with self.driver.session(database=self.database) as session:
            def work(tx):
                record = tx.run(
                    "MATCH (n:GraphNode {id: $id}) "
                    "OPTIONAL MATCH (n)-[r]-() "
                    "RETURN n, count(r) AS relationship_count",
                    id=node_id,
                ).single()
                if not record:
                    return False, None
                if record["relationship_count"] > 0:
                    return True, "connected"
                tx.run("MATCH (n:GraphNode {id: $id}) DELETE n", id=node_id).consume()
                return True, "deleted"
            found, result = session.execute_write(work)
        if not found:
            raise APIError(404, "node_not_found", f"Node '{node_id}' was not found")
        if result == "connected":
            raise APIError(409, "node_has_relationships",
                           "Node has relationships; delete or reassign them first")
        return {"deleted": True, "id": node_id}

    def create_relationship(self, rel_type: str, source_id: str, target_id: str, properties: dict):
        # DELETE: rel_id = str(uuid4())
        rel_id = properties.pop("id", None)
        if not rel_id:
            raise APIError(400, "missing_id", "An 'id' must be provided in properties")
            
        query = (
            "MATCH (s:GraphNode {id: $source_id}), (t:GraphNode {id: $target_id}) "
            f"CREATE (s)-[r:`{rel_type}`]->(t) "
            "SET r = $properties "
            "RETURN r, s, t"
        )
        props = {**properties, "id": rel_id}
        with self.driver.session(database=self.database) as session:
            record = session.execute_write(
                lambda tx: tx.run(
                    query, source_id=source_id, target_id=target_id, properties=props
                ).single()
            )
        if not record:
            # Distinguish missing endpoints for a useful client response.
            with self.driver.session(database=self.database) as session:
                endpoints = session.run(
                    "MATCH (n:GraphNode) WHERE n.id IN $ids RETURN collect(n.id) AS ids",
                    ids=[source_id, target_id],
                ).single()["ids"]
            missing = [item for item in {source_id, target_id} if item not in endpoints]
            raise APIError(404, "endpoint_not_found",
                           f"Relationship endpoint(s) not found: {', '.join(sorted(missing))}")
        return self._relationship_dict(record["r"], record["s"], record["t"])

    def get_relationship(self, rel_id: str):
        with self.driver.session(database=self.database) as session:
            record = session.run(
                "MATCH (s:GraphNode)-[r]->(t:GraphNode) WHERE r.id = $id "
                "RETURN r, s, t", id=rel_id
            ).single()
        if not record:
            raise APIError(404, "relationship_not_found",
                           f"Relationship '{rel_id}' was not found")
        return self._relationship_dict(record["r"], record["s"], record["t"])

    def list_relationships(self, node_id: str, direction: str, limit: int, offset: int):
        patterns = {
            "outgoing": "(n)-[r]->(other)",
            "incoming": "(other)-[r]->(n)",
            "both": "(n)-[r]-(other)",
        }
        pattern = patterns[direction]
        query = (
            f"MATCH (n:GraphNode {{id: $id}}) MATCH {pattern} "
            "RETURN r, startNode(r) AS s, endNode(r) AS t "
            "ORDER BY r.id SKIP $offset LIMIT $limit"
        )
        with self.driver.session(database=self.database) as session:
            exists = session.run(
                "MATCH (n:GraphNode {id: $id}) RETURN n", id=node_id
            ).single()
            if not exists:
                raise APIError(404, "node_not_found", f"Node '{node_id}' was not found")
            records = session.run(query, id=node_id, offset=offset, limit=limit)
            return [self._relationship_dict(r["r"], r["s"], r["t"]) for r in records]

    def patch_relationship(self, rel_id: str, properties: dict):
        with self.driver.session(database=self.database) as session:
            record = session.execute_write(
                lambda tx: tx.run(
                    "MATCH (s:GraphNode)-[r]->(t:GraphNode) WHERE r.id = $id "
                    "SET r += $properties RETURN r, s, t",
                    id=rel_id, properties=properties,
                ).single()
            )
        if not record:
            raise APIError(404, "relationship_not_found",
                           f"Relationship '{rel_id}' was not found")
        return self._relationship_dict(record["r"], record["s"], record["t"])

    def delete_relationship(self, rel_id: str):
        with self.driver.session(database=self.database) as session:
            deleted = session.execute_write(
                lambda tx: tx.run(
                    "MATCH ()-[r]->() WHERE r.id = $id DELETE r RETURN count(r) AS deleted",
                    id=rel_id,
                ).single()["deleted"]
            )
        if not deleted:
            raise APIError(404, "relationship_not_found",
                           f"Relationship '{rel_id}' was not found")
        return {"deleted": True, "id": rel_id}
