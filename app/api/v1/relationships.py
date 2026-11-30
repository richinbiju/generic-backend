from fastapi import APIRouter, Depends, Query, status

from app.api.v1.dependencies import get_graph_service
from app.schemas.relationship import RelationshipCreate, RelationshipPatch
from app.services.graph_service import GraphService

router = APIRouter(prefix="/relationships", tags=["relationships"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_relationship(payload: RelationshipCreate,
                        service: GraphService = Depends(get_graph_service)):
    return service.create_relationship(payload)


@router.get("/{relationship_id}")
def get_relationship(relationship_id: str,
                     service: GraphService = Depends(get_graph_service)):
    return service.get_relationship(relationship_id)


@router.patch("/{relationship_id}")
def patch_relationship(relationship_id: str, payload: RelationshipPatch,
                       service: GraphService = Depends(get_graph_service)):
    return service.patch_relationship(relationship_id, payload)


@router.delete("/{relationship_id}")
def delete_relationship(relationship_id: str,
                        service: GraphService = Depends(get_graph_service)):
    return service.delete_relationship(relationship_id)


@router.get("/by-node/{node_id}")
def list_node_relationships(
    node_id: str,
    direction: str = Query(default="both", pattern="^(outgoing|incoming|both)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: GraphService = Depends(get_graph_service),
):
    return {
        "items": service.list_relationships(node_id, direction, limit, offset),
        "limit": limit,
        "offset": offset,
        "direction": direction,
    }
