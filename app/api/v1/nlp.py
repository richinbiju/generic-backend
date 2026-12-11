from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import APIRouter, Depends

from app.api.v1.dependencies import get_graph_service, get_telemetry_service
from app.schemas.nlp import NLPRequest, NLPResponse
from app.services.nlp_service import parse_query
from app.services.graph_service import GraphService
from app.services.telemetry_service import TelemetryService

router = APIRouter(prefix="/nlp", tags=["nlp"])

def _resolve_time_range(time_range: str | None) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    if time_range == "last_24_hours":
        return now - timedelta(hours=24), now
    if time_range == "last_7_days":
        return now - timedelta(days=7), now
    if time_range == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0), now
    if time_range == "yesterday":
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return end - timedelta(days=1), end
    # default to last 1 hour
    return now - timedelta(hours=1), now

@router.post("/query", response_model=NLPResponse)
async def nlp_query(
    payload: NLPRequest,
    graph_svc: GraphService = Depends(get_graph_service),
    telemetry_svc: TelemetryService = Depends(get_telemetry_service),
):
    parsed = await parse_query(payload.query)
    intent = parsed.get("intent")

    if intent == "unknown" or not intent:
        return NLPResponse(
            success=False,
            intent="unknown",
            message=parsed.get("error", "I could not understand that query."),
        )

    try:
        if intent == "get_telemetry":
            asset_id = parsed.get("asset_id")
            if not asset_id:
                return NLPResponse(success=False, intent=intent, message="No asset_id detected.")
            
            time_range = parsed.get("time_range")
            start, end = _resolve_time_range(time_range)
            
            data = await telemetry_svc.get_asset_telemetry(asset_id, start, end)
            return NLPResponse(success=True, intent=intent, data=data)

        elif intent == "get_subtree":
            asset_id = parsed.get("asset_id")
            depth = int(parsed.get("depth", 2))
            if not asset_id:
                return NLPResponse(success=False, intent=intent, message="No asset_id detected.")
            req = SimpleNamespace(
                relationship_type="HAS_FACILITY",
                depth=depth,
                direction="outgoing",
            )
            data = graph_svc.get_subgraph(asset_id, req)
            return NLPResponse(success=True, intent=intent, data=data)

        elif intent == "get_relationships":
            asset_id = parsed.get("asset_id")
            if not asset_id:
                return NLPResponse(success=False, intent=intent, message="No asset_id detected.")
            data = graph_svc.list_relationships(asset_id, direction="both", limit=50, offset=0)
            return NLPResponse(success=True, intent=intent, data=data)

        else:
            return NLPResponse(success=False, intent=intent, message="Unsupported intent.")

    except Exception as e:
        return NLPResponse(success=False, intent=intent, message=str(e))