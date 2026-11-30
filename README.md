# Generic Graph CRUD API

A minimal, schema-free FastAPI backend for CRUD operations on Neo4j nodes and relationships.

## Scope

- Generic node CRUD with multiple labels and flexible Neo4j-compatible properties.
- Generic relationship CRUD with arbitrary validated relationship types.
- Basic structural validation.
- Node ID uniqueness constraint.
- Parameterized property values and validated Cypher identifiers.
- Node deletion is rejected while relationships remain attached.
- Docker Compose development environment.

This is intentionally not yet the OIL INDIA domain schema. Relationship compatibility, hierarchy rules, cardinality, cycle detection, telemetry, Kafka, and other domain capabilities are future increments.

## Requirements

- Docker Engine and Docker Compose plugin.
- Alternatively, Python 3.12+ and a reachable Neo4j 5 instance.

## Run with Docker

```bash
cp .env.example .env
# Edit .env and set a strong local password.
docker compose up --build
```

API: http://localhost:8000  
Swagger UI: http://localhost:8000/docs  
Neo4j Browser: http://localhost:7474

The API waits for Neo4j's health check before starting.

## Run locally

Start Neo4j separately, then:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

For local execution, `.env` should use `NEO4J_URI=bolt://localhost:7687`.

## API examples

Create a node:

```bash
curl -X POST http://localhost:8000/api/v1/nodes \\
  -H "Content-Type: application/json" \\
  -d '{"labels":["Facility","Equipment"],"properties":{"name":"Pump P-201A","kind":"Equipment"}}'
```

Create a relationship (replace IDs with IDs returned by node creation):

```bash
curl -X POST http://localhost:8000/api/v1/relationships \\
  -H "Content-Type: application/json" \\
  -d '{"type":"HAS_PARENT_1","source_id":"NODE_ID_1","target_id":"NODE_ID_2","properties":{}}'
```

List nodes:

```bash
curl "http://localhost:8000/api/v1/nodes?limit=50&offset=0"
```

List relationships for a node:

```bash
curl "http://localhost:8000/api/v1/relationships/by-node/NODE_ID?direction=both"
```

## Data model notes

Every node receives:
- A reserved `GraphNode` label used for generic lookup and the unique `id` constraint.
- One or more caller-supplied labels.
- A generated UUID stored in `id`.

Every relationship receives a generated UUID stored in `id`.

Neo4j properties are not arbitrary nested JSON. This MVP accepts primitive values and primitive arrays. Nested objects, null property values, and arrays containing nested values are rejected. Store complex structures as separate nodes or serialize them deliberately in a later design decision.

Relationship IDs are application-managed and checked by lookup, but this initial Community Edition setup does not install a database-level relationship uniqueness constraint. If concurrent relationship creation with caller-supplied IDs is introduced later, revisit enforcement. In this MVP IDs are generated server-side.

## Tests

```bash
pytest
```

The included tests cover request validation. Database integration tests will be added as the repository grows.
