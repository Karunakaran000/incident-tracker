from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def liveness():
    """Process is up (used by Docker / load-balancer health checks; no dependencies)."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(db: Session = Depends(get_db)):
    """Process can reach the database."""
    db.execute(text("SELECT 1"))
    return {"status": "ready"}
