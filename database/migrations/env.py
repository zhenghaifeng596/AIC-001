from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection

from ai_company.db import Base
from ai_company.db import models as _models  # noqa: F401 - registers all tables
from ai_company.db.session import normalize_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    configured = os.environ.get("DATABASE_URL") or config.get_main_option("sqlalchemy.url")
    if not configured:
        raise RuntimeError(
            "DATABASE_URL is required, for example "
            "postgresql+psycopg://postgres@127.0.0.1:55432/ai_company_test"
        )
    return normalize_database_url(configured)


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    provided_connection: Connection | None = config.attributes.get("connection")
    if provided_connection is not None:
        run_migrations_online(provided_connection)
    else:
        engine = create_engine(get_database_url(), poolclass=pool.NullPool)
        try:
            with engine.connect() as connection:
                run_migrations_online(connection)
        finally:
            engine.dispose()
