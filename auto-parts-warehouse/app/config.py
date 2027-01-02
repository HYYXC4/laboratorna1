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


# --- Лабораторна 5: аутентифікація -----------------------------------------
# У продакшні AUTH_SECRET_KEY обов'язково задавати через змінну середовища;
# значення за замовчуванням — лише для локальної розробки та демо.
DEFAULT_AUTH_SECRET_KEY = "dev-only-change-me-secret-key-please-rotate-in-production"


def get_auth_secret_key() -> str:
    return os.environ.get("AUTH_SECRET_KEY", DEFAULT_AUTH_SECRET_KEY)


def get_access_token_expire_minutes() -> int:
    return int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


def get_refresh_token_expire_days() -> int:
    return int(os.environ.get("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
