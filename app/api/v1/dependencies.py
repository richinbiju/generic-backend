from fastapi import Depends

from app.core.database import get_driver
from app.repositories.neo4j_repository import Neo4jRepository
from app.repositories.timescale_repository import TimescaleRepository
from app.services.graph_service import GraphService
from app.services.telemetry_service import TelemetryService


def get_graph_service():
    return GraphService(Neo4jRepository(get_driver()))


def get_telemetry_service():
    return TelemetryService(
        neo4j=Neo4jRepository(get_driver()),
        ts=TimescaleRepository(),
    )