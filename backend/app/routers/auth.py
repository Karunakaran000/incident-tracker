import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import AuthContext, get_auth
from ..errors import ApiError
from ..models import AuthSession, User
from ..schemas import AuthOut, ChangePasswordIn, LoginIn, MeOut
from ..security import (
    burn_password_check,
    hash_password,
    hash_token,
    needs_rehash,
    new_token,
    tokens_equal,
    validate_password,
    verify_password,
)
from ..timeutil import aware, utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])
audit = logging.getLogger("audit")
MAX_SESSIONS_PER_USER = 10

# One message for every login failure (bad password, unknown user, disabled, locked)
# so the endpoint cannot be used to discover which accounts exist.
_INVALID = ("invalid_credentials", "Invalid credentials, or the account is temporarily locked.")


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.cookie_name,
        token,
        max_age=s.session_absolute_hours * 3600,
        httponly=True,  # not readable from JavaScript (XSS cannot steal it)
        secure=s.cookie_secure,
        samesite="strict",
        path="/",
    )


def _clear_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.cookie_name, path="/", httponly=True, secure=s.cookie_secure, samesite="strict")


def _register_failure(user: User, db: Session) -> None:
    s = get_settings()
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
    if user.failed_login_attempts >= s.max_failed_logins:
        user.locked_until = utcnow() + timedelta(minutes=s.lockout_minutes)
        user.failed_login_attempts = 0
        audit.warning("account locked user_id=%s", user.id)
    db.commit()


@router.post("/login", response_model=AuthOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    user = db.scalar(select(User).where(User.email == body.email).with_for_update())
    now = utcnow()

    if user is None or not user.is_active or user.password_hash is None:
        burn_password_check(body.password)  # equalise timing with the real path
        audit.info("login failed (no usable account)")
        raise ApiError(401, *_INVALID)

    if user.locked_until and aware(user.locked_until) > now:
        burn_password_check(body.password)
        audit.info("login rejected (locked) user_id=%s", user.id)
        raise ApiError(401, *_INVALID)

    if not verify_password(body.password, user.password_hash):
        _register_failure(user, db)
        audit.info("login failed user_id=%s", user.id)
        raise ApiError(401, *_INVALID)

    if needs_rehash(user.password_hash):  # transparently upgrade old parameters
        user.password_hash = hash_password(body.password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    # Fresh random token on every login (prevents session fixation).
    token = new_token()
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.expires_at < now))
    session = AuthSession(
        token_hash=hash_token(token),
        user_id=user.id,
        csrf_token=new_token(),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=s.session_absolute_hours),
        user_agent=request.headers.get("user-agent", "")[:255],
    )
    db.add(session)
    db.flush()
    stale = db.scalars(
        select(AuthSession.id)
        .where(AuthSession.user_id == user.id)
        .order_by(AuthSession.created_at.desc(), AuthSession.id.desc())
        .offset(MAX_SESSIONS_PER_USER)
    ).all()
    if stale:
        db.execute(delete(AuthSession).where(AuthSession.id.in_(stale)))
    db.commit()

    _set_cookie(response, token)
    audit.info("login ok user_id=%s", user.id)
    return AuthOut(user=MeOut.from_user(user), csrf_token=session.csrf_token)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    token = request.cookies.get(s.cookie_name)
    response = Response(status_code=204)
    if token:
        session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        if session is not None:
            if not tokens_equal(request.headers.get("x-csrf-token", ""), session.csrf_token):
                raise ApiError(403, "csrf_failed", "Missing or invalid CSRF token.")
            db.delete(session)  # the token is dead server-side, not just forgotten by the browser
            db.commit()
    _clear_cookie(response)
    return response


@router.get("/me", response_model=AuthOut)
def me(ctx: AuthContext = Depends(get_auth)):
    return AuthOut(user=MeOut.from_user(ctx.user), csrf_token=ctx.session.csrf_token)


@router.post("/change-password", response_model=AuthOut)
def change_password(body: ChangePasswordIn, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    user = ctx.user
    if user.password_hash is None or not verify_password(body.current_password, user.password_hash):
        _register_failure(user, db)
        raise ApiError(400, "invalid_current_password", "Current password is incorrect.")
    try:
        validate_password(body.new_password, user.email, user.name)
    except ValueError as exc:
        raise ApiError(422, "weak_password", str(exc)) from None
    if verify_password(body.new_password, user.password_hash):
        raise ApiError(422, "weak_password", "New password must differ from the current one.")

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.failed_login_attempts = 0
    # Sign out every other device.
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != ctx.session.id))
    db.commit()
    audit.info("password changed user_id=%s", user.id)
    return AuthOut(user=MeOut.from_user(user), csrf_token=ctx.session.csrf_token)
