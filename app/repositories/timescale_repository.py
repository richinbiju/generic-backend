from datetime import datetime
from typing import List, Optional
import asyncpg

from app.core.database import get_pg_pool


class TimescaleRepository:
    async def insert_reading(
        self,
        tag_id: str,
        value: float,
        quality: str = "GOOD",
        time: Optional[datetime] = None,
    ) -> None:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO telemetry (time, tag_id, value, quality)
                VALUES (COALESCE($1, NOW()), $2, $3, $4)
                """,
                time, tag_id, value, quality,
            )

    async def insert_bulk(self, readings: List[dict]) -> int:
        pool = await get_pg_pool()
        rows = [
            (r.get("time"), r["tag_id"], r.get("value"), r.get("quality", "GOOD"))
            for r in readings
        ]
        async with pool.acquire() as conn:
            await conn.executemany(
                """
                INSERT INTO telemetry (time, tag_id, value, quality)
                VALUES (COALESCE($1, NOW()), $2, $3, $4)
                """,
                rows,
            )
        return len(rows)

    async def get_series(
        self,
        tag_ids: List[str],
        start: datetime,
        end: datetime,
    ) -> List[dict]:
        if not tag_ids:
            return []
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT time, tag_id, value, quality
                FROM telemetry
                WHERE tag_id = ANY($1::text[])
                  AND time >= $2
                  AND time <= $3
                ORDER BY time DESC
                """,
                tag_ids, start, end,
            )
        return [dict(r) for r in rows]