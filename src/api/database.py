"""Database session management for production-facing API modules."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DEFAULT_DATABASE_URL = "sqlite:///data/app.db"


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


def get_database_url() -> str:
    """Return the configured auth database URL."""
    return os.getenv("AUTH_DATABASE_URL", DEFAULT_DATABASE_URL)


def _build_engine():
    database_url = get_database_url()
    if database_url.startswith("sqlite:///"):
        sqlite_path = database_url.replace("sqlite:///", "", 1)
        Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(database_url, future=True, pool_pre_ping=True)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for FastAPI dependencies."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_app_tables() -> None:
    """Create MVP application tables when migrations are not applied yet."""
    from api import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_schema_compatibility()


def _ensure_sqlite_schema_compatibility() -> None:
    """Apply tiny SQLite-only compatibility upgrades for local MVP databases."""
    if not get_database_url().startswith("sqlite:///"):
        return
    inspector = inspect(engine)
    if "knowledge_documents" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("knowledge_documents")}
    with engine.begin() as connection:
        if "source_hash" not in columns:
            connection.execute(text("ALTER TABLE knowledge_documents ADD COLUMN source_hash VARCHAR(64)"))
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_knowledge_documents_source_hash "
                "ON knowledge_documents (source_hash)"
            )
        )
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_knowledge_documents_project_hash "
                "ON knowledge_documents (project_id, source_hash)"
            )
        )
