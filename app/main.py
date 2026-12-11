from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.health import router as health_router
from app.api.v1.nodes import router as nodes_router
from app.api.v1.relationships import router as relationships_router
from app.api.v1.bulk import router as bulk_router
from app.api.v1.telemetry import router as telemetry_router
from app.core.config import settings
from app.core.database import (
    get_driver, close_driver, get_pg_pool, close_pg_pool,
)
from app.core.errors import register_exception_handlers
from app.core.kafka import start_consumer, stop_consumer

from app.api.v1.nlp import router as nlp_router

@asynccontextmanager
async def lifespan(_: FastAPI):
    driver = get_driver()
    driver.verify_connectivity()

    from app.repositories.neo4j_repository import Neo4jRepository
    Neo4jRepository(driver).ensure_constraints()

    await get_pg_pool()
    await start_consumer()

    yield

    await stop_consumer()
    await close_pg_pool()
    close_driver()


app = FastAPI(
    title="Generic Graph CRUD API",
    description="Schema-free CRUD API for Neo4j nodes and relationships.",
    version="0.1.0",
    lifespan=lifespan,
    debug=True,
)
register_exception_handlers(app)

app.include_router(health_router, prefix="/api/v1")
app.include_router(nodes_router, prefix="/api/v1")
app.include_router(relationships_router, prefix="/api/v1")
app.include_router(bulk_router, prefix="/api/v1")
app.include_router(telemetry_router, prefix="/api/v1")
app.include_router(nlp_router, prefix="/api/v1")