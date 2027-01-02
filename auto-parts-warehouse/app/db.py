"""Рушій, фабрика сесій і межа транзакції.

Межа транзакції винесена в залежність FastAPI ``get_db``:

* репозиторії та сервісний шар лише виконують операції (``flush``), але
  ніколи не роблять ``commit`` самі;
* ``get_db`` відкриває сесію на запит, фіксує транзакцію, якщо обробник
  відпрацював без винятків, і відкочує її у протилежному випадку.

Той самий принцип для скриптів/тестів дає контекстний менеджер
``session_scope`` — одна транзакція на одиницю роботи.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_database_url

DATABASE_URL = get_database_url()

_engine_kwargs: dict = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    # check_same_thread=False — сесії створюються в різних потоках (демо гонки,
    # тести); timeout=30 — чекати на write-lock SQLite замість миттєвого BUSY.
    _engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}

engine = create_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Залежність FastAPI: сесія на запит + коміт/відкат на виході (межа транзакції)."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Та сама межа транзакції для скриптів (seed, демо) і тестів."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
