from fastapi import APIRouter, Depends, status
from app.api.v1.dependencies import get_graph_service
from app.schemas.bulk import BulkImportPayload
from app.services.graph_service import GraphService

router = APIRouter(prefix="/bulk", tags=["bulk"])

@router.post("/import", status_code=status.HTTP_201_CREATED)
def bulk_import(payload: BulkImportPayload, service: GraphService = Depends(get_graph_service)):
    return service.bulk_import(payload)