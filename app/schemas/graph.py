from pydantic import BaseModel, Field

class GraphResponse(BaseModel):
    nodes: list[dict]
    relationships: list[dict]

class SubgraphRequest(BaseModel):
    relationship_type: str = Field(default="HAS_FACILITY")
    depth: int = Field(default=3, ge=1, le=10)
    direction: str = Field(default="outgoing", pattern="^(outgoing|incoming|both)$")