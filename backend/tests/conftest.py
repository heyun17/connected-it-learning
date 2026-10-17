"""Tests use an isolated temporary SQLite database, never the user's PostgreSQL.

The environment variable is set BEFORE importing application database modules,
which create a SQLAlchemy engine at import time.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

# Deliberately override even a DATABASE_URL passed by the host / Compose shell.
# Every test subsequently creates its OWN tempfile-backed SQLite database.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["SESSION_SECRET"] = "test-only-not-for-production"

from server.db.database import Base  # noqa: E402
from server.db.loader import load_seed_data  # noqa: E402


@pytest.fixture
def db_factory(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    """Database is independent of both app data and other tests."""
    database_path = tmp_path / "isolated-test.sqlite3"
    engine: Engine = create_engine(
        f"sqlite+pysqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield factory
    engine.dispose()


@pytest.fixture
def db(db_factory: sessionmaker[Session]) -> Iterator[Session]:
    with db_factory() as connection:
        yield connection
        connection.rollback()


@pytest.fixture
def populated_db(db: Session) -> Session:
    inserted = load_seed_data(db)
    assert inserted == 5
    return db
