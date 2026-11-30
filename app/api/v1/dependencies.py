from fastapi import Depends

from app.core.database import get_driver
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.graph_service import GraphService


def get_graph_service():
    return GraphService(Neo4jRepository(get_driver()))
