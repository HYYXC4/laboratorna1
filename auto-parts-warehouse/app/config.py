"""Конфігурація застосунку.

Єдине джерело правди про URL бази даних — змінна середовища DATABASE_URL.
Її читають і рушій SQLAlchemy (app/db.py), і Alembic (alembic/env.py),
тому схема, міграції та застосунок завжди працюють з однією базою.
"""

from __future__ import annotations

import os

DEFAULT_DATABASE_URL = "postgresql+psycopg2://app:app@localhost:5432/autoparts"


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
