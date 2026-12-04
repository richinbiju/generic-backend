from typing import Any, Optional
from pydantic import BaseModel, Field

class BulkNode(BaseModel):
    id: str
    labels: list[str]
    properties: dict[str, Any] = Field(default_factory=dict)

class BulkRelationship(BaseModel):
    type: str
    source_id: str
    target_id: str
    properties: dict[str, Any] = Field(default_factory=dict)

class BulkImportPayload(BaseModel):
    nodes: list[BulkNode]
    relationships: list[BulkRelationship]