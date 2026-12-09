from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class TelemetryReading(BaseModel):
    time: datetime
    value: Optional[float]
    quality: str


class TagSeries(BaseModel):
    tag_id: str
    source_id: str
    unit: Optional[str]
    measurement: Optional[str]
    series: list[TelemetryReading]


class AssetTelemetryResponse(BaseModel):
    asset_id: str
    asset_name: Optional[str]
    start: datetime
    end: datetime
    tags: list[TagSeries]


class TelemetryIngestItem(BaseModel):
    tag_id: str
    source_id: str
    value: float
    quality: str = "GOOD"
    time: Optional[datetime] = None


class TelemetryBulkIngest(BaseModel):
    readings: list[TelemetryIngestItem]