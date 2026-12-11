from pydantic import BaseModel
from typing import Optional, Any


class NLPRequest(BaseModel):
    query: str


class NLPResponse(BaseModel):
    success: bool
    intent: Optional[str] = None
    message: Optional[str] = None
    data: Optional[Any] = None