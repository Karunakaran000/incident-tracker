import os
import tempfile

# Must be set before the app is imported (settings + engine are created at import time).
_tmp = tempfile.mkdtemp(prefix="tracker-tests-")
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/test.db",
    ADMIN_EMAIL="admin@example.com",
    ADMIN_PASSWORD="Tangerine-Orbit-2026!",
    ADMIN_NAME="Root Admin",
    COOKIE_SECURE="false",
    MAX_FAILED_LOGINS="3",
    LOCKOUT_MINUTES="15",
    ENABLE_DOCS="false",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import security  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

ADMIN_EMAIL, ADMIN_PASSWORD = "admin@example.com", "Tangerine-Orbit-2026!"


@pytest.fixture(autouse=True)
def cheap_hashing(monkeypatch, request):
    if request.node.get_closest_marker("production_scrypt"):
        return
    monkeypatch.setattr(security, "_N", 2**10)


class Session:
    """A TestClient plus its CSRF token, mimicking one browser."""

    def __init__(self):
        self.http = TestClient(app)
        self.csrf = ""

    def login(self, email, password):
        r = self.http.post("/api/auth/login", json={"email": email, "password": password})
        if r.status_code == 200:
            self.csrf = r.json()["csrf_token"]
        return r

    def request(self, method, path, **kw):
        headers = {**kw.pop("headers", {}), "X-CSRF-Token": self.csrf}
        return self.http.request(method, path, headers=headers, **kw)

    def get(self, path, **kw):
        return self.http.get(path, **kw)

    def post(self, path, json=None, **kw):
        return self.request("POST", path, json=json, **kw)

    def patch(self, path, json=None, **kw):
        return self.request("PATCH", path, json=json, **kw)


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app):  # runs lifespan: migrations + bootstrap admin
        pass
    yield


@pytest.fixture
def admin(client):
    s = Session()
    assert s.login(ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 200
    return s


@pytest.fixture
def make_user(admin):
    """Create a user through the real admin API and return a signed-in Session for them."""
    counter = {"n": 0}

    def _make(role, finish_onboarding=True):
        counter["n"] += 1
        email = f"{role}{counter['n']}@example.com"
        temp, final = "Temporary-Passphrase-1", f"Final-Passphrase-{counter['n']}-xyz"
        r = admin.post("/api/admin/users", {"name": f"{role.title()} User", "email": email, "role": role, "password": temp})
        assert r.status_code == 201, r.text
        s = Session()
        assert s.login(email, temp).status_code == 200
        s.user_id, s.email, s.final_password = r.json()["id"], email, final
        if finish_onboarding:
            r = s.post("/api/auth/change-password", {"current_password": temp, "new_password": final})
            assert r.status_code == 200, r.text
        return s

    return _make
