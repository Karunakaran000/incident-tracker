"""Password hashing, token handling and password policy.

Standard library only (hashlib.scrypt / hmac / secrets) so it is easy to audit
and has no native dependency. scrypt parameters follow the OWASP Password
Storage Cheat Sheet (N=2^15, r=8, p=3).
"""
import base64
import hashlib
import hmac
import secrets
import threading
import unicodedata

_N, _R, _P = 2**15, 8, 3
_SALT_BYTES = 16
_DKLEN = 32
_MAXMEM = 128 * 1024 * 1024
_MAX_N = 2**17  # refuse absurd parameters coming from a tampered hash string

# scrypt needs ~32 MiB per hash; cap concurrency so a burst of logins cannot
# exhaust container memory (also limits CPU-based DoS).
_slots = threading.BoundedSemaphore(4)

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

_COMMON = {
    "password1234", "password12345", "123456789012", "qwertyuiop12", "letmein12345",
    "administrator", "admin1234567", "welcome12345", "iloveyou1234", "changeme1234",
    "passw0rd1234", "p@ssw0rd1234", "1234567890ab", "abc123456789", "qwerty123456",
}


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _normalize(password: str) -> bytes:
    return unicodedata.normalize("NFKC", password).encode("utf-8")


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _slots:
        return hashlib.scrypt(_normalize(password), salt=salt, n=n, r=r, p=p, dklen=_DKLEN, maxmem=_MAXMEM)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _derive(password, salt, _N, _R, _P)
    return f"scrypt${_N}${_R}${_P}${_b64(salt)}${_b64(digest)}"


def _parse(stored: str):
    scheme, n, r, p, salt, digest = stored.split("$")
    if scheme != "scrypt":
        raise ValueError("unknown scheme")
    n, r, p = int(n), int(r), int(p)
    if not (2 <= n <= _MAX_N and 1 <= r <= 16 and 1 <= p <= 16):
        raise ValueError("unreasonable parameters")
    return n, r, p, base64.b64decode(salt, validate=True), base64.b64decode(digest, validate=True)


def verify_password(password: str, stored: str) -> bool:
    try:
        n, r, p, salt, expected = _parse(stored)
        actual = _derive(password, salt, n, r, p)
    except Exception:
        return False
    return hmac.compare_digest(actual, expected)


def needs_rehash(stored: str) -> bool:
    try:
        n, r, p, _, _ = _parse(stored)
    except Exception:
        return True
    return (n, r, p) != (_N, _R, _P)


_dummy_hash = None
_dummy_lock = threading.Lock()


def burn_password_check(password: str) -> None:
    """Spend the same time as a real verification (used for unknown accounts)."""
    global _dummy_hash
    with _dummy_lock:
        if _dummy_hash is None:
            _dummy_hash = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _dummy_hash)


def validate_password(password: str, email: str = "", name: str = "") -> None:
    """Raise ValueError with a user-facing message if the password is unacceptable."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters long.")
    lowered = password.lower()
    if lowered in _COMMON or len(set(lowered)) < 4:
        raise ValueError("Password is too common or too repetitive.")
    local = email.split("@")[0].lower() if email else ""
    if local and len(local) >= 4 and local in lowered:
        raise ValueError("Password must not contain your email name.")
    first = name.split()[0].lower() if name.split() else ""
    if len(first) >= 4 and first in lowered:
        raise ValueError("Password must not contain your name.")


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Only the SHA-256 of a session token is stored, so a DB leak does not leak sessions."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
