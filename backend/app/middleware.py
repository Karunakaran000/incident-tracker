import logging
import re
import time
import uuid
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import Settings

access_log = logging.getLogger("access")
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
_RID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def _origin_ok(origin: str, host: str, allowed: tuple) -> bool:
    if origin.rstrip("/") in allowed:
        return True
    try:
        return bool(host) and urlparse(origin).netloc.lower() == host.lower()
    except ValueError:
        return False


def install_middleware(app: FastAPI, settings: Settings) -> None:
    @app.middleware("http")
    async def _guard(request: Request, call_next):
        inbound = request.headers.get("x-request-id", "")
        request.state.request_id = inbound if _RID.match(inbound) else uuid.uuid4().hex
        started = time.perf_counter()

        # Defence in depth against cross-site requests (also covers login CSRF):
        # a browser-supplied Origin must match the Host the request was addressed to.
        if request.method in UNSAFE:
            origin = request.headers.get("origin")
            if origin and not _origin_ok(origin, request.headers.get("host", ""), settings.allowed_origins):
                return JSONResponse(
                    {"code": "bad_origin", "detail": "Cross-origin request blocked."}, status_code=403
                )

        response = await call_next(request)

        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        access_log.info(
            "%s %s -> %s %.0fms rid=%s",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
            request.state.request_id,
        )
        return response
