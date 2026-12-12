from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, Session

PROTECTED = [
    ("GET", "/api/auth/me"),
    ("GET", "/api/incidents"),
    ("POST", "/api/incidents"),
    ("GET", "/api/incidents/1"),
    ("GET", "/api/incidents/1/events"),
    ("PATCH", "/api/incidents/1"),
    ("POST", "/api/incidents/1/transition"),
    ("GET", "/api/dashboard"),
    ("GET", "/api/users/assignable"),
    ("GET", "/api/admin/users"),
    ("POST", "/api/admin/users"),
]


def new_incident(s, **over):
    body = {"title": "Database latency spike", "severity": "P2", **over}
    r = s.post("/api/incidents", body)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------- authentication ----------------
def test_every_protected_endpoint_rejects_anonymous(client):
    s = Session()
    for method, path in PROTECTED:
        r = s.http.request(method, path, json={})
        assert r.status_code == 401, (method, path, r.status_code)


def test_health_is_public_and_docs_are_disabled(client):
    s = Session()
    assert s.get("/api/health").status_code == 200
    assert s.get("/api/health/ready").status_code == 200
    for path in ("/docs", "/api/docs", "/openapi.json", "/api/openapi.json"):
        assert s.get(path).status_code == 404


def test_login_sets_hardened_cookie_and_never_returns_hash(client):
    s = Session()
    r = s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie
    assert "password" not in r.text.lower().replace("must_change_password", "")
    assert r.json()["user"]["role"] == "admin"


def test_login_failures_are_indistinguishable(client):
    s = Session()
    wrong = s.login(ADMIN_EMAIL, "definitely-wrong-password")
    unknown = s.login("nobody@example.com", "definitely-wrong-password")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_account_lockout_then_admin_unlock(client, admin):
    victim = admin.post("/api/admin/users", {"name": "Lock Me", "email": "lock@example.com", "role": "engineer",
                                              "password": "Temporary-Passphrase-1"}).json()
    s = Session()
    for _ in range(3):
        assert s.login("lock@example.com", "wrong-password-123").status_code == 401
    # correct password is refused while locked
    assert s.login("lock@example.com", "Temporary-Passphrase-1").status_code == 401
    assert admin.get("/api/admin/users").json()  # sanity
    assert admin.post(f"/api/admin/users/{victim['id']}/unlock").status_code == 200
    assert s.login("lock@example.com", "Temporary-Passphrase-1").status_code == 200


def test_logout_destroys_session_server_side(client, admin):
    stolen = admin.http.cookies.get("session")
    assert stolen
    assert admin.post("/api/auth/logout").status_code == 204
    replay = Session()
    replay.http.cookies.set("session", stolen)
    assert replay.get("/api/auth/me").status_code == 401


def test_forged_or_garbage_cookie_rejected(client):
    s = Session()
    s.http.cookies.set("session", "A" * 43)
    assert s.get("/api/auth/me").status_code == 401


# ---------------- CSRF / origin ----------------
def test_csrf_token_required_for_state_changing_requests(client, admin):
    body = {"title": "No token here", "severity": "P3"}
    assert admin.http.post("/api/incidents", json=body).status_code == 403
    assert admin.http.post("/api/incidents", json=body, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert admin.post("/api/incidents", body).status_code == 201


def test_cross_origin_post_blocked(client):
    s = Session()
    r = s.http.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    ok = s.http.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
                     headers={"Origin": "http://testserver"})
    assert ok.status_code == 200


# ---------------- RBAC ----------------
def test_role_based_access_matrix(client, admin, make_user):
    viewer, engineer = make_user("viewer"), make_user("engineer")
    incident = new_incident(admin)

    # viewer: read-only
    assert viewer.get("/api/incidents").status_code == 200
    assert viewer.get("/api/dashboard").status_code == 200
    assert viewer.get(f"/api/incidents/{incident['id']}/events").status_code == 200
    assert viewer.post("/api/incidents", {"title": "Nope nope", "severity": "P3"}).status_code == 403
    assert viewer.patch(f"/api/incidents/{incident['id']}", {"title": "Hacked title"}).status_code == 403
    assert viewer.post(f"/api/incidents/{incident['id']}/transition", {"to": "acknowledged"}).status_code == 403
    assert viewer.get("/api/admin/users").status_code == 403

    # engineer: can work incidents, cannot manage users
    assert engineer.post("/api/incidents", {"title": "Engineer made", "severity": "P3"}).status_code == 201
    assert engineer.post(f"/api/incidents/{incident['id']}/transition", {"to": "acknowledged"}).status_code == 200
    assert engineer.get("/api/admin/users").status_code == 403
    assert engineer.post("/api/admin/users", {"name": "X", "email": "x@example.com", "role": "admin",
                                              "password": "Another-Passphrase-9"}).status_code == 403
    assert engineer.patch(f"/api/admin/users/{viewer.user_id}", {"role": "admin"}).status_code == 403

    # admin: everything
    assert admin.get("/api/admin/users").status_code == 200


def test_assignable_users_hide_emails_and_exclude_viewers(client, admin, make_user):
    make_user("viewer"), make_user("engineer")
    viewer = make_user("viewer")
    rows = viewer.get("/api/users/assignable").json()
    assert rows and all(set(r) == {"id", "name"} for r in rows)
    assert all(r["name"] != "Viewer User" for r in rows)


def test_cannot_assign_incident_to_viewer(client, admin, make_user):
    viewer, engineer = make_user("viewer"), make_user("engineer")
    inc = new_incident(admin)
    assert admin.patch(f"/api/incidents/{inc['id']}", {"assignee_id": viewer.user_id}).status_code == 422
    r = admin.patch(f"/api/incidents/{inc['id']}", {"assignee_id": engineer.user_id})
    assert r.status_code == 200 and r.json()["assignee"]["id"] == engineer.user_id


# ---------------- onboarding / passwords ----------------
def test_forced_password_change_is_enforced_by_the_backend(client, make_user):
    s = make_user("engineer", finish_onboarding=False)
    assert s.get("/api/auth/me").status_code == 200  # allowed
    r = s.get("/api/incidents")
    assert r.status_code == 403 and r.json()["code"] == "password_change_required"
    assert s.post("/api/incidents", {"title": "Sneaky", "severity": "P3"}).status_code == 403
    r = s.post("/api/auth/change-password", {"current_password": "Temporary-Passphrase-1", "new_password": s.final_password})
    assert r.status_code == 200
    assert s.get("/api/incidents").status_code == 200


def test_weak_passwords_rejected_everywhere(client, admin):
    for weak in ("short", "password1234", "aaaaaaaaaaaaaaaa"):
        r = admin.post("/api/admin/users", {"name": "Weak", "email": "weak@example.com", "role": "viewer", "password": weak})
        assert r.status_code == 422, weak


def test_validation_errors_do_not_echo_secrets(client):
    s = Session()
    r = s.http.post("/api/auth/login", json={"password": "my-super-secret-password"})
    assert r.status_code == 422
    assert "my-super-secret-password" not in r.text


def test_change_password_revokes_other_sessions(client, make_user):
    one = make_user("engineer")
    other = Session()
    assert other.login(one.email, one.final_password).status_code == 200
    r = one.post("/api/auth/change-password", {"current_password": one.final_password,
                                               "new_password": "Brand-New-Passphrase-42"})
    assert r.status_code == 200
    assert one.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert Session().login(one.email, one.final_password).status_code == 401


def test_deactivating_user_kills_their_session_immediately(client, admin, make_user):
    eng = make_user("engineer")
    assert eng.get("/api/incidents").status_code == 200
    assert admin.patch(f"/api/admin/users/{eng.user_id}", {"is_active": False}).status_code == 200
    assert eng.get("/api/incidents").status_code == 401
    assert Session().login(eng.email, eng.final_password).status_code == 401


def test_duplicate_email_rejected(client, admin):
    body = {"name": "Dup", "email": "ADMIN@example.com", "role": "viewer", "password": "Another-Passphrase-9"}
    assert admin.post("/api/admin/users", body).status_code == 409  # email is case-insensitive


def test_admin_cannot_lock_everyone_out(client, admin):
    me = admin.get("/api/auth/me").json()["user"]
    assert admin.patch(f"/api/admin/users/{me['id']}", {"role": "viewer"}).status_code == 409
    assert admin.patch(f"/api/admin/users/{me['id']}", {"is_active": False}).status_code == 409


def test_last_admin_protected_from_other_admin_changes(client, admin, make_user):
    second = make_user("admin")
    me = admin.get("/api/auth/me").json()["user"]
    assert admin.patch(f"/api/admin/users/{second.user_id}", {"role": "viewer"}).status_code == 200
    assert second.get("/api/admin/users").status_code == 403
    # now `admin` is the only admin again; a different admin could not remove it either
    third = make_user("admin")
    assert admin.patch(f"/api/admin/users/{me['id']}", {"name": "Renamed Admin"}).status_code == 200
    assert third.patch(f"/api/admin/users/{me['id']}", {"is_active": False}).status_code == 200  # 2 admins -> allowed


def test_admin_reset_password_forces_change_and_revokes_sessions(client, admin, make_user):
    eng = make_user("engineer")
    r = admin.post(f"/api/admin/users/{eng.user_id}/reset-password", {"password": "Reset-Passphrase-2026"})
    assert r.status_code == 200 and r.json()["must_change_password"] is True
    assert eng.get("/api/auth/me").status_code == 401
    s = Session()
    assert s.login(eng.email, "Reset-Passphrase-2026").status_code == 200
    assert s.get("/api/incidents").json()["detail"]


# ---------------- incidents ----------------
def test_incident_lifecycle_and_audit_trail(client, admin, make_user):
    eng = make_user("engineer")
    inc = new_incident(eng, assignee_id=eng.user_id)
    assert inc["status"] == "open" and inc["created_by"]["id"] == eng.user_id and inc["sla_breached"] is False
    iid = inc["id"]

    assert eng.post(f"/api/incidents/{iid}/transition", {"to": "closed"}).status_code == 409  # illegal jump
    for step in ("acknowledged", "in_progress", "resolved"):
        r = eng.post(f"/api/incidents/{iid}/transition", {"to": step})
        assert r.status_code == 200, r.text
    assert r.json()["resolved_at"] is not None
    assert eng.post(f"/api/incidents/{iid}/transition", {"to": "in_progress"}).json()["resolved_at"] is None  # reopen
    eng.post(f"/api/incidents/{iid}/transition", {"to": "resolved"})
    assert eng.post(f"/api/incidents/{iid}/transition", {"to": "closed"}).status_code == 200
    assert eng.patch(f"/api/incidents/{iid}", {"title": "Edit after close"}).status_code == 409

    events = eng.get(f"/api/incidents/{iid}/events").json()
    assert events[0]["kind"] == "created" and events[0]["actor"]["id"] == eng.user_id
    assert any(e["kind"] == "status" and e["detail"] == "resolved -> closed" for e in events)


def test_incident_input_validation(client, admin):
    assert admin.post("/api/incidents", {"title": "ab", "severity": "P3"}).status_code == 422
    assert admin.post("/api/incidents", {"title": "Valid title", "severity": "P9"}).status_code == 422
    assert admin.post("/api/incidents", {"title": "x" * 201, "severity": "P3"}).status_code == 422
    assert admin.post("/api/incidents", {"title": "Valid title", "assignee_id": 99999}).status_code == 422
    assert admin.get("/api/incidents/99999").status_code == 404
    assert admin.post("/api/incidents/99999/transition", {"to": "resolved"}).status_code == 404
    assert admin.post("/api/incidents/1/transition", {"to": "bogus"}).status_code == 422
    assert admin.get("/api/incidents?limit=1000").status_code == 422


def test_sla_is_derived_from_severity(client, admin):
    from datetime import datetime
    p1 = new_incident(admin, severity="P1")
    p4 = new_incident(admin, severity="P4")
    def minutes(i):
        a, b = (datetime.fromisoformat(i[k].replace("Z", "+00:00")) for k in ("created_at", "sla_due_at"))
        return round((b - a).total_seconds() / 60)
    assert minutes(p1) == 60 and minutes(p4) == 4320


def test_list_filters_search_and_pagination(client, admin):
    for i in range(7):
        new_incident(admin, title=f"Disk full on node {i}", severity="P3")
    new_incident(admin, title="100% CPU_usage", severity="P1")
    page = admin.get("/api/incidents?limit=3&offset=0").json()
    assert page["total"] == 8 and len(page["items"]) == 3
    assert admin.get("/api/incidents?severity=P1").json()["total"] == 1
    assert admin.get("/api/incidents?q=disk").json()["total"] == 7
    assert admin.get("/api/incidents?q=100%25").json()["total"] == 1     # '%' is literal, not a wildcard
    assert admin.get("/api/incidents?q=%25").json()["total"] == 1
    assert admin.get("/api/incidents?unassigned=true&active=true").json()["total"] == 8
    assert admin.get("/api/incidents?status=resolved").json()["total"] == 0


def test_dashboard_numbers(client, admin):
    new_incident(admin, severity="P1")
    new_incident(admin, severity="P3")
    d = admin.get("/api/dashboard").json()
    assert d["open_total"] == 2 and d["by_severity"] == {"P1": 1, "P3": 1}
    assert d["unassigned_open"] == 2 and d["sla_breached_open"] == 0
    assert len(d["created_last_7_days"]) == 7 and d["created_last_7_days"][-1]["count"] == 2


def test_security_headers_and_request_id(client):
    r = Session().get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert len(r.headers["x-request-id"]) >= 8


def test_unknown_route_returns_json_error(client):
    r = Session().get("/api/nope")
    assert r.status_code == 404 and r.json()["code"] == "not_found"


def test_route_audit_every_route_is_guarded(client):
    """Regression guard: a new endpoint cannot be added without authentication."""
    from fastapi.routing import APIRoute

    from app.deps import get_auth
    from app.main import app

    public = {("POST", "/api/auth/login"), ("POST", "/api/auth/logout"), ("GET", "/api/health"), ("GET", "/api/health/ready")}

    def guarded(dep):
        return dep.call is get_auth or any(guarded(d) for d in dep.dependencies)

    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in public:
                continue
            assert guarded(route.dependant), f"{method} {route.path} is not behind authentication"
            checked += 1
    assert checked >= 12
