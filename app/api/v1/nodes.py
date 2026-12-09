from fastapi import APIRouter, Depends, Query, status

from app.api.v1.dependencies import get_graph_service
from app.schemas.node import NodeCreate, NodePatch
from app.services.graph_service import GraphService
from app.schemas.graph import SubgraphRequest, GraphResponse


router = APIRouter(prefix="/nodes", tags=["nodes"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_node(payload: NodeCreate, service: GraphService = Depends(get_graph_service)):
    return service.create_node(payload)

@router.get("/graph", response_model=GraphResponse)
def get_full_graph(service: GraphService = Depends(get_graph_service)):
    return service.get_full_graph()


@router.post("/{node_id}/subgraph", response_model=GraphResponse)
def get_subgraph(
    node_id: str,
    payload: SubgraphRequest,
    service: GraphService = Depends(get_graph_service),
):
    return service.get_subgraph(node_id, payload)

@router.get("")
def list_nodes(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: GraphService = Depends(get_graph_service),
):
    return {"items": service.list_nodes(limit, offset), "limit": limit, "offset": offset}


@router.get("/{node_id}")
def get_node(node_id: str, service: GraphService = Depends(get_graph_service)):
    return service.get_node(node_id)


@router.patch("/{node_id}")
def patch_node(node_id: str, payload: NodePatch,
               service: GraphService = Depends(get_graph_service)):
    return service.patch_node(node_id, payload)


@router.delete("/{node_id}")
def delete_node(node_id: str, service: GraphService = Depends(get_graph_service)):
    return service.delete_node(node_id)


