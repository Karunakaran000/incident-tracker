"""Additive, idempotent schema migration.

The first version of the app created its tables with create_all(), which never
alters existing tables. To keep existing data (and existing Docker volumes)
working, this adds any columns/indexes the models define that the live
database lacks. It only ever ADDs; it never drops or rewrites data.
A Postgres advisory lock serialises concurrent starts (several ECS/EKS tasks).
For destructive/complex changes later, adopt Alembic.
"""
import logging

from sqlalchemy import inspect, text
from sqlalchemy.schema import CreateColumn

from .db import Base

log = logging.getLogger("migrations")
_LOCK_KEY = 727_274_001


def run_migrations(engine) -> None:
    with engine.begin() as conn:
        dialect = conn.dialect
        if dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})

        Base.metadata.create_all(conn)  # creates missing tables only

        insp = inspect(conn)
        quote = dialect.identifier_preparer.quote
        for table in Base.metadata.sorted_tables:
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                ddl = CreateColumn(column).compile(dialect=dialect)
                conn.execute(text(f"ALTER TABLE {quote(table.name)} ADD COLUMN {ddl}"))
                log.info("added column %s.%s", table.name, column.name)
                if dialect.name == "postgresql":
                    for fk in column.foreign_keys:
                        target = fk.column
                        conn.execute(
                            text(
                                f"ALTER TABLE {quote(table.name)} "
                                f"ADD CONSTRAINT {quote('fk_' + table.name + '_' + column.name)} "
                                f"FOREIGN KEY ({quote(column.name)}) "
                                f"REFERENCES {quote(target.table.name)} ({quote(target.name)})"
                            )
                        )

        for table in Base.metadata.sorted_tables:
            for index in table.indexes:
                index.create(conn, checkfirst=True)
