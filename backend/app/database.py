"""SQLAlchemy 2.x database engine, session factory, and Base declaration.

Production scaling note:
    Swap SQLite for PostgreSQL + pgvector (or pair PostgreSQL with Qdrant/Milvus)
    so Stage-1 cosine similarity executes via HNSW/IVFFlat index queries rather
    than in-memory NumPy scans over JSON embedding columns.
"""

from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def build_engine(database_url: str | None = None):
    """Create a SQLAlchemy engine configured for SQLite or Postgres."""
    url = database_url or get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(target_engine=None) -> None:
    """Create all database tables if they do not already exist."""
    from app import models  # noqa: F401  Ensure all models are registered on Base.metadata

    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
