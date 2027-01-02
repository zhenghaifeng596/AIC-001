from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    if database_url.startswith("postgresql+psycopg://"):
        return database_url
    raise ValueError("DATABASE_URL must be a PostgreSQL URL")


def create_database_engine(database_url: str) -> Engine:
    """Create an engine for the explicit PostgreSQL URL.

    The database URL is never logged. Callers read it from the environment.
    """

    return create_engine(normalize_database_url(database_url), pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
