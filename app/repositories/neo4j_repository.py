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
            # 1. Base GraphNode Constraint
            session.run(
                "CREATE CONSTRAINT graph_node_id IF NOT EXISTS "
                "FOR (n:GraphNode) REQUIRE n.id IS UNIQUE"
            ).consume()

            # 2. Domain-Specific Unique Constraints
            session.run("CREATE CONSTRAINT site_id_unique IF NOT EXISTS FOR (s:Site) REQUIRE s.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT facility_id_unique IF NOT EXISTS FOR (f:Facility) REQUIRE f.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT port_id_unique IF NOT EXISTS FOR (p:Port) REQUIRE p.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT property_id_unique IF NOT EXISTS FOR (pr:Property) REQUIRE pr.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT network_id_unique IF NOT EXISTS FOR (n:Network) REQUIRE n.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT document_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE").consume()
            session.run("CREATE CONSTRAINT event_id_unique IF NOT EXISTS FOR (ev:Event) REQUIRE ev.id IS UNIQUE").consume()

            # 3. Domain-Specific Indexes
            session.run("CREATE INDEX property_tag_lookup IF NOT EXISTS FOR (pr:Property) ON (pr.tag_id, pr.source_id, pr.status)").consume()
            session.run("CREATE INDEX facility_kind_idx IF NOT EXISTS FOR (f:Facility) ON (f.kind, f.sub_kind)").consume()
            session.run("CREATE INDEX event_time_idx IF NOT EXISTS FOR (ev:Event) ON (ev.start_time, ev.status)").consume()

            # 4. Additional Indexes
            session.run("CREATE INDEX network_id_idx IF NOT EXISTS FOR (n:Network) ON (n.network_id)").consume()
            session.run("CREATE INDEX sensor_tag_idx IF NOT EXISTS FOR (s:Sensor) ON (s.tag_id)").consume()
            session.run("CREATE INDEX event_status_idx IF NOT EXISTS FOR (ev:Event) ON (ev.status)").consume()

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
        from uuid import uuid4
        rel_id = str(uuid4())
        
        query = (
            "MATCH (s:GraphNode {id: $source_id}), (t:GraphNode {id: $target_id}) "
            f"CREATE (s)-[r:`{rel_type}`]->(t) "
            "SET r = $properties "
            "SET r.id = $rel_id "
            "RETURN r, s, t"
        )
        props = {**properties}
        with self.driver.session(database=self.database) as session:
            record = session.execute_write(
                lambda tx: tx.run(
                    query, source_id=source_id, target_id=target_id, properties=props, rel_id=rel_id
                ).single()
            )
        if not record:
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

    def bulk_import(self, nodes: list, relationships: list):
        node_query = """
        UNWIND $nodes AS node
        CREATE (n:GraphNode)
        SET n = node.properties
        SET n.id = node.id
        FOREACH (label IN node.labels | SET n:$(label)) 
        RETURN count(n)
        """
        # Note: Pure Cypher cannot dynamically add labels in a FOREACH.
        # We have to group by label combinations and run multiple queries.
        
        # Group nodes by their label combinations
        label_groups = {}
        for node in nodes:
            label_key = ":".join(node["labels"])
            if label_key not in label_groups:
                label_groups[label_key] = []
            label_groups[label_key].append(node)

        with self.driver.session(database=self.database) as session:
            def work(tx):
                # 1. Create Nodes
                for label_key, group_nodes in label_groups.items():
                    label_clause = f":{label_key}" if label_key else ""
                    query = f"""
                    UNWIND $nodes AS node
                    CREATE (n:GraphNode{label_clause})
                    SET n = node.properties
                    SET n.id = node.id
                    """
                    tx.run(query, nodes=group_nodes).consume()

                # 2. Create Relationships
                rel_groups = {}
                for rel in relationships:
                    if rel["type"] not in rel_groups:
                        rel_groups[rel["type"]] = []
                    rel_groups[rel["type"]].append(rel)
                
                for rel_type, group_rels in rel_groups.items():
                    rel_query = f"""
                    UNWIND $relationships AS rel
                    MATCH (s:GraphNode {{id: rel.source_id}})
                    MATCH (t:GraphNode {{id: rel.target_id}})
                    CREATE (s)-[r:{rel_type}]->(t)
                    SET r = rel.properties
                    SET r.id = randomUUID()
                    """
                    tx.run(rel_query, relationships=group_rels).consume()
                    
                # Since we don't have APOC, we have to group by relationship type
                rel_groups = {}
                for rel in relationships:
                    if rel["type"] not in rel_groups:
                        rel_groups[rel["type"]] = []
                    rel_groups[rel["type"]].append(rel)
                
                for rel_type, group_rels in rel_groups.items():
                    rel_query = f"""
                    UNWIND $relationships AS rel
                    MATCH (s:GraphNode {{id: rel.source_id}})
                    MATCH (t:GraphNode {{id: rel.target_id}})
                    CREATE (s)-[r:{rel_type}]->(t)
                    SET r = rel.properties
                    """
                    tx.run(rel_query, relationships=group_rels).consume()

            session.execute_write(work)
            
        return {"status": "success", "nodes_created": len(nodes), "relationships_created": len(relationships)}