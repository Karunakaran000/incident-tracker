import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import OperationalError

from .bootstrap import ensure_admin, purge_expired_sessions
from .config import get_settings
from .db import SessionLocal, engine
from .errors import install_error_handlers
from .middleware import install_middleware
from .migrations import run_migrations
from .routers import auth, dashboard, health, incidents, users

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("startup")


def _prepare_database() -> None:
    for attempt in range(1, 31):  # Postgres may still be starting
        try:
            run_migrations(engine)
            break
        except OperationalError as exc:
            log.warning("database not ready (attempt %s/30): %s", attempt, exc.__class__.__name__)
            time.sleep(2)
    else:
        raise RuntimeError("database not reachable")
    with SessionLocal() as db:
        ensure_admin(db, settings)
        purge_expired_sessions(db)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _prepare_database()
    yield


app = FastAPI(
    title="Incident Tracker",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.enable_docs else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if settings.enable_docs else None,
)
install_middleware(app, settings)
install_error_handlers(app)
for module in (health, auth, users, incidents, dashboard):
    app.include_router(module.router)
