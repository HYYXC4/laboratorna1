"""Фікстури тестів: файлова SQLite-БД на тест (потрібна потокам демо гонок)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import app
from app.models import Base


@pytest.fixture()
def engine(tmp_path):
    # На Windows tmp_path містить зворотні слеші — для URL потрібні прямі.
    db_url = "sqlite:///" + str(tmp_path / "test.db").replace("\\", "/")
    eng = create_engine(
        db_url,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def SessionFactory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db_session(SessionFactory) -> Iterator[Session]:
    session = SessionFactory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def client(SessionFactory) -> Iterator[TestClient]:
    """Клієнт із тією самою межею транзакції, що й продакшн-залежність."""

    def override_get_db() -> Iterator[Session]:
        session = SessionFactory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
