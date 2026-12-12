"""Uniform error responses: {"code": ..., "detail": ...}. Never leaks internals or submitted values."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app")

_HTTP_CODES = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 413: "payload_too_large"}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, detail: str):
        self.status_code, self.code, self.detail = status_code, code, detail


def _respond(request: Request, status: int, code: str, detail: str, **extra) -> JSONResponse:
    body = {"code": code, "detail": detail, **extra}
    rid = getattr(request.state, "request_id", None)
    if rid and status >= 500:
        body["request_id"] = rid
    return JSONResponse(body, status_code=status)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        return _respond(request, exc.status_code, exc.code, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        # Only field + message are returned: pydantic's default echoes the submitted
        # value ("input"), which would leak passwords back in login errors.
        errors = []
        for err in exc.errors():
            field = ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query"))
            message = str(err.get("msg", "Invalid value")).removeprefix("Value error, ")
            errors.append({"field": field, "message": message})
        return _respond(request, 422, "validation_error", "Validation failed.", errors=errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        return _respond(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(OperationalError)
    async def _db_down(request: Request, exc: OperationalError):
        log.error("database unavailable: %s", exc.__class__.__name__)
        return _respond(request, 503, "database_unavailable", "The service is temporarily unavailable.")

    @app.exception_handler(SQLAlchemyError)
    async def _db_error(request: Request, exc: SQLAlchemyError):
        log.exception("database error")
        return _respond(request, 500, "internal_error", "Something went wrong.")

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error")
        return _respond(request, 500, "internal_error", "Something went wrong.")
