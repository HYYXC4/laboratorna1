"""Середовище Alembic.

URL бази даних — з DATABASE_URL (той самий, що й у застосунку), metadata —
з моделей SQLAlchemy. Для SQLite вмикається batch-режим, бо SQLite не
підтримує ALTER COLUMN; на PostgreSQL міграції виконуються звичайним шляхом.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import get_database_url
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=get_database_url().startswith("sqlite"),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_database_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            context.run_migrations()


# env.py виконується лише командою alembic; у нових версіях Alembic
# context.is_running_as_script() прибрано, тож гард робимо сумісним.
_is_script = getattr(context, "is_running_as_script", lambda: True)()
if _is_script:
    if getattr(context.config.cmd_opts, "offline", False):
        run_migrations_offline()
    else:
        run_migrations_online()
