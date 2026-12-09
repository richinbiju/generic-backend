from datetime import datetime, timedelta, timezone

from app.core.errors import APIError
from app.repositories.neo4j_repository import Neo4jRepository
from app.repositories.timescale_repository import TimescaleRepository


class TelemetryService:
    def __init__(self, neo4j: Neo4jRepository, ts: TimescaleRepository):
        self.neo4j = neo4j
        self.ts = ts

    async def get_asset_telemetry(
        self,
        asset_id: str,
        start: datetime | None,
        end: datetime | None,
    ):
        # 1. Fetch asset + its active tags from Neo4j
        asset = self.neo4j.get_node(asset_id)
        asset_name = asset["properties"].get("name")

        tags = self._fetch_active_tags(asset_id)
        if not tags:
            return {
                "asset_id": asset_id,
                "asset_name": asset_name,
                "start": start,
                "end": end,
                "tags": [],
            }

        # 2. Query TimescaleDB
        tag_ids    = [t["tag_id"] for t in tags]
        source_ids = [t["source_id"] for t in tags]

        readings = await self.ts.get_series(
            tag_ids, source_ids, start, end,
        )

        # 3. Group readings by (tag_id, source_id)
        by_pair: dict[tuple[str, str], list[dict]] = {}
        for r in readings:
            by_pair.setdefault((r["tag_id"], r["source_id"]), []).append(
                {"time": r["time"], "value": r["value"], "quality": r["quality"]}
            )

        # 4. Merge with tag metadata
        merged = []
        for t in tags:
            merged.append({
                "tag_id":    t["tag_id"],
                "source_id": t["source_id"],
                "unit":      t.get("unit"),
                "measurement": t.get("measurement"),
                "series":    by_pair.get((t["tag_id"], t["source_id"]), []),
            })

        return {
            "asset_id": asset_id,
            "asset_name": asset_name,
            "start": start,
            "end": end,
            "tags": merged,
        }

    def _fetch_active_tags(self, asset_id: str) -> list[dict]:
        query = (
            "MATCH (a:GraphNode {id: $asset_id}) "
            "MATCH (a)-[:HAS_SUBASSET]->(:Sensor) "
            "      -[:HAS_PROPERTY]->(p:Property) "
            "WHERE p.status = 'Active' "
            "      AND p.tag_id IS NOT NULL "
            "      AND p.source_id IS NOT NULL "
            "RETURN p.tag_id AS tag_id, "
            "       p.source_id AS source_id, "
            "       p.unit AS unit, "
            "       p.name AS measurement"
        )
        with self.neo4j.driver.session(database=self.neo4j.database) as session:
            records = session.run(query, asset_id=asset_id)
            return [dict(r) for r in records]

    async def ingest_one(self, item):
        await self.ts.insert_reading(
            tag_id=item.tag_id,
            source_id=item.source_id,
            value=item.value,
            quality=item.quality,
            time=item.time,
        )
        return {"inserted": 1}

    async def ingest_bulk(self, payload):
        rows = [
            {
                "tag_id": r.tag_id,
                "source_id": r.source_id,
                "value": r.value,
                "quality": r.quality,
                "time": r.time,
            }
            for r in payload.readings
        ]
        count = await self.ts.insert_bulk(rows)
        return {"inserted": count}