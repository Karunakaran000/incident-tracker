"""An existing database created by the first version of the app must upgrade in place."""
import sqlite3

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

import conftest  # noqa: F401  (sets env before app import)
from app.bootstrap import ensure_admin
from app.config import get_settings
from app.migrations import run_migrations
from app.models import Incident, User

LEGACY_DDL = """
CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL, email VARCHAR(200) NOT NULL UNIQUE);
CREATE TABLE incidents (
  id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, description TEXT NOT NULL, severity VARCHAR(2) NOT NULL,
  status VARCHAR(20) NOT NULL, assignee_id INTEGER REFERENCES users(id), created_at DATETIME NOT NULL,
  sla_due_at DATETIME NOT NULL, resolved_at DATETIME);
CREATE TABLE incident_events (
  id INTEGER PRIMARY KEY, incident_id INTEGER NOT NULL REFERENCES incidents(id), kind VARCHAR(30) NOT NULL,
  detail VARCHAR(300) NOT NULL, created_at DATETIME NOT NULL);
INSERT INTO users VALUES (1,'Asha','asha@example.com'),(2,'Ravi','ravi@example.com');
INSERT INTO incidents VALUES (1,'Legacy outage','kept','P1','in_progress',1,'2026-12-01 10:00:00','2026-12-01 11:00:00',NULL);
INSERT INTO incident_events VALUES (1,1,'created','severity P1','2026-12-01 10:00:00');
"""


def test_legacy_database_is_upgraded_without_data_loss(tmp_path):
    path = tmp_path / "legacy.db"
    con = sqlite3.connect(path)
    con.executescript(LEGACY_DDL)
    con.commit()
    con.close()

    engine = create_engine(f"sqlite:///{path}")
    run_migrations(engine)
    run_migrations(engine)  # idempotent

    insp = inspect(engine)
    user_cols = {c["name"] for c in insp.get_columns("users")}
    assert {"password_hash", "role", "is_active", "must_change_password", "failed_login_attempts", "locked_until"} <= user_cols
    assert {"created_by_id"} <= {c["name"] for c in insp.get_columns("incidents")}
    assert {"actor_id"} <= {c["name"] for c in insp.get_columns("incident_events")}
    assert insp.has_table("auth_sessions")

    with Session(engine) as db:
        asha = db.get(User, 1)
        assert (asha.name, asha.email, asha.role, asha.is_active, asha.password_hash) == ("Asha", "asha@example.com", "engineer", True, None)
        inc = db.get(Incident, 1)
        assert inc.title == "Legacy outage" and inc.assignee.name == "Asha" and inc.status == "in_progress"
        assert db.execute(text("SELECT count(*) FROM incident_events")).scalar() == 1

        # a legacy user whose email matches ADMIN_EMAIL is promoted instead of duplicated
        s = get_settings()
        object.__setattr__(s, "admin_email", "asha@example.com")
        try:
            ensure_admin(db, s)
        finally:
            object.__setattr__(s, "admin_email", "admin@example.com")
        db.refresh(asha)
        assert asha.role == "admin" and asha.password_hash.startswith("scrypt$")
        assert db.execute(text("SELECT count(*) FROM users")).scalar() == 2
