from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.dependencies import get_telemetry_service
from app.schemas.telemetry import (
    AssetTelemetryResponse,
    TelemetryBulkIngest,
    TelemetryIngestItem,
)
from app.services.telemetry_service import TelemetryService

router = APIRouter(tags=["telemetry"])


@router.get("/facilities/{asset_id}/telemetry", response_model=AssetTelemetryResponse)
async def get_asset_telemetry(
    asset_id: str,
    start: Optional[datetime] = Query(default=None),
    end: Optional[datetime] = Query(default=None),
    service: TelemetryService = Depends(get_telemetry_service),
):
    now = datetime.now(timezone.utc)
    end = end or now
    start = start or (end - timedelta(hours=1))
    return await service.get_asset_telemetry(asset_id, start, end)


@router.post("/telemetry/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_one(
    payload: TelemetryIngestItem,
    service: TelemetryService = Depends(get_telemetry_service),
):
    return await service.ingest_one(payload)


@router.post("/telemetry/ingest/bulk", status_code=status.HTTP_201_CREATED)
async def ingest_bulk(
    payload: TelemetryBulkIngest,
    service: TelemetryService = Depends(get_telemetry_service),
):
    return await service.ingest_bulk(payload)