"""Authentication / authorisation dependencies. Every protected route goes through these."""
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .errors import ApiError
from .middleware import UNSAFE
from .models import AuthSession, User
from .permissions import has_permission
from .security import hash_token, tokens_equal
from .timeutil import aware, utcnow

_TOUCH_EVERY = timedelta(seconds=60)


@dataclass
class AuthContext:
    user: User
    session: AuthSession


def _unauthenticated() -> ApiError:
    return ApiError(401, "not_authenticated", "Authentication required.")


def get_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    """Resolve the session cookie to a live server-side session, enforce CSRF on writes."""
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    if not token or len(token) > 200:
        raise _unauthenticated()

    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if session is None:
        raise _unauthenticated()

    now = utcnow()
    idle = timedelta(minutes=settings.session_idle_minutes)
    user = session.user
    if aware(session.expires_at) <= now or aware(session.last_seen_at) + idle <= now or not user.is_active:
        db.delete(session)
        db.commit()
        raise _unauthenticated()

    if request.method in UNSAFE:
        if not tokens_equal(request.headers.get("x-csrf-token", ""), session.csrf_token):
            raise ApiError(403, "csrf_failed", "Missing or invalid CSRF token.")

    if now - aware(session.last_seen_at) > _TOUCH_EVERY:
        session.last_seen_at = now
        db.commit()
    return AuthContext(user=user, session=session)


def current_user(ctx: AuthContext = Depends(get_auth)) -> User:
    if ctx.user.must_change_password:
        raise ApiError(403, "password_change_required", "You must change your password before continuing.")
    return ctx.user


def require(permission: str):
    """Route guard: `Depends(require(INCIDENT_WRITE))`. Enforced on the server for every request."""

    def guard(user: User = Depends(current_user)) -> User:
        if not has_permission(user.role, permission):
            raise ApiError(403, "forbidden", "You do not have permission to perform this action.")
        return user

    return guard
