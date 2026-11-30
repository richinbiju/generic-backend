from fastapi import APIRouter, Depends
from neo4j import Driver

from app.core.database import get_driver

router = APIRouter(tags=["health"])


@router.get("/health")
def health(driver: Driver = Depends(get_driver)):
    driver.verify_connectivity()
    return {"status": "ok", "database": "neo4j"}
