import logging

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import Settings
from .models import AuthSession, User
from .security import hash_password, validate_password
from .timeutil import utcnow

log = logging.getLogger("bootstrap")


def ensure_admin(db: Session, settings: Settings) -> None:
    """Create the first administrator from ADMIN_EMAIL / ADMIN_PASSWORD.

    Runs only while no admin exists, so restarting never resets a password.
    An existing (legacy, password-less) user with the same email is promoted.
    """
    if db.scalar(select(func.count()).select_from(User).where(User.role == "admin")):
        return
    if not settings.admin_email or not settings.admin_password:
        log.warning("No administrator exists. Set ADMIN_EMAIL and ADMIN_PASSWORD and restart.")
        return
    try:
        validate_password(settings.admin_password, settings.admin_email, settings.admin_name)
    except ValueError as exc:
        raise RuntimeError(f"ADMIN_PASSWORD rejected: {exc}") from None

    user = db.scalar(select(User).where(User.email == settings.admin_email))
    if user is None:
        user = User(name=settings.admin_name, email=settings.admin_email)
        db.add(user)
    user.role = "admin"
    user.is_active = True
    user.must_change_password = False
    user.password_hash = hash_password(settings.admin_password)
    db.commit()
    log.info("Bootstrap administrator ready: %s", settings.admin_email)


def purge_expired_sessions(db: Session) -> None:
    db.execute(delete(AuthSession).where(AuthSession.expires_at < utcnow()))
    db.commit()
