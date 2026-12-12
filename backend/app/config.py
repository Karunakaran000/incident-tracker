"""Environment-driven settings. Fails fast on missing/invalid configuration."""
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Union

from sqlalchemy.engine import URL


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    return default if raw is None else raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int, lo: int, hi: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(f"{name} must be an integer") from None
    if not lo <= value <= hi:
        raise RuntimeError(f"{name} must be between {lo} and {hi}")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: Union[str, URL]
    cookie_secure: bool
    session_idle_minutes: int
    session_absolute_hours: int
    max_failed_logins: int
    lockout_minutes: int
    enable_docs: bool
    admin_email: Optional[str]
    admin_password: Optional[str]
    admin_name: str
    allowed_origins: tuple
    log_level: str

    @property
    def cookie_name(self) -> str:
        # The __Host- prefix makes browsers reject the cookie unless it is Secure,
        # has Path=/ and no Domain attribute. Only usable over HTTPS.
        return "__Host-session" if self.cookie_secure else "session"


@lru_cache
def get_settings() -> Settings:
    url = os.getenv("DATABASE_URL")
    if not url:
        password = os.getenv("DB_PASSWORD")
        if not password:
            raise RuntimeError("Set DATABASE_URL, or DB_HOST/DB_USER/DB_PASSWORD/DB_NAME")
        url = URL.create(
            "postgresql+psycopg2",
            username=os.getenv("DB_USER", "tracker"),
            password=password,  # URL.create escapes special characters safely
            host=os.getenv("DB_HOST", "db"),
            port=_int("DB_PORT", 5432, 1, 65535),
            database=os.getenv("DB_NAME", "tracker"),
        )
    origins = tuple(o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip())
    return Settings(
        database_url=url,
        cookie_secure=_bool("COOKIE_SECURE", False),
        session_idle_minutes=_int("SESSION_IDLE_MINUTES", 60, 1, 24 * 60),
        session_absolute_hours=_int("SESSION_ABSOLUTE_HOURS", 12, 1, 24 * 30),
        max_failed_logins=_int("MAX_FAILED_LOGINS", 5, 1, 100),
        lockout_minutes=_int("LOCKOUT_MINUTES", 15, 1, 24 * 60),
        enable_docs=_bool("ENABLE_DOCS", False),
        admin_email=(os.getenv("ADMIN_EMAIL") or "").strip().lower() or None,
        admin_password=os.getenv("ADMIN_PASSWORD") or None,
        admin_name=(os.getenv("ADMIN_NAME") or "Administrator").strip() or "Administrator",
        allowed_origins=origins,
        log_level=(os.getenv("LOG_LEVEL") or "INFO").upper(),
    )
