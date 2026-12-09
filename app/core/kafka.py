import asyncio
import json
import logging

from aiokafka import AIOKafkaConsumer

from app.core.config import settings
from app.repositories.timescale_repository import TimescaleRepository

logger = logging.getLogger("kafka")
logging.basicConfig(level=logging.INFO)

_consumer: AIOKafkaConsumer | None = None
_task = None  # asyncio.Task
_repo = TimescaleRepository()

BATCH_SIZE = 100
BATCH_TIMEOUT_SEC = 1.0


async def _consume_loop():
    global _consumer
    _consumer = AIOKafkaConsumer(
        settings.kafka_topic,
        bootstrap_servers=settings.kafka_bootstrap,
        group_id=settings.kafka_group_id,
        enable_auto_commit=True,
        auto_offset_reset="latest",
    )
    await _consumer.start()
    logger.info(f"Kafka consumer started on {settings.kafka_topic}")

    batch: list[dict] = []
    last_flush = asyncio.get_event_loop().time()

    try:
        async for msg in _consumer:
            try:
                payload = json.loads(msg.value.decode("utf-8"))
                batch.append({
                    "tag_id":    payload["tag_id"],
                    "source_id": payload["source_id"],
                    "value":     float(payload["value"]),
                    "quality":   payload.get("quality", "GOOD"),
                    "time":      payload.get("time"),
                })
            except Exception as e:
                logger.warning(f"Bad message dropped: {e}")

            now = asyncio.get_event_loop().time()
            if len(batch) >= BATCH_SIZE or (now - last_flush) >= BATCH_TIMEOUT_SEC:
                if batch:
                    await _flush(batch)
                    batch = []
                last_flush = now
    finally:
        if batch:
            await _flush(batch)
        await _consumer.stop()
        logger.info("Kafka consumer stopped")


async def _flush(batch: list[dict]):
    try:
        await _repo.insert_bulk(batch)
        logger.info(f"Wrote {len(batch)} telemetry rows")
    except Exception as e:
        logger.error(f"Bulk insert failed: {e}")


async def start_consumer():
    global _task
    _task = asyncio.create_task(_consume_loop())


async def stop_consumer():
    global _task
    if _task:
        _task.cancel()
        try:
            await _task
        except Exception:
            pass
        _task = None