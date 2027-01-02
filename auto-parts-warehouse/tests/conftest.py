"""Каркас тестового оточення (лабораторна 8): три базові фікстури.

1. ``engine`` — **окрема тестова БД на кожен тест**: файлова SQLite у
   ``tmp_path`` (файл потрібен потокам демо гонок — `check_same_thread=False`).
   Жоден тест не бачить даних іншого; схема будується один раз на тест.
2. ``client`` — HTTP-клієнт (TestClient) із перевизначеною межею транзакції:
   та сама `get_db`, що в продакшні (коміт після успіху, відкат після помилки),
   тому наскрізні тести йдуть через справжні маршрути, сервіси й обробники помилок.
3. ``*_account`` / ``*_headers`` — автентифіковані контексти трьох ролей
   (admin / employee / два customer), побудовані справжнім хешуванням пароля
   і справжнім логіном через API.

Допоміжні: ``SessionFactory``/``db_session`` — для сервісних тестів повз HTTP
(гонка залишку в test_n1_and_race). Міграції окремо покриті test_migrations
і тестом `alembic check` (test_lab8_critical).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import app
from app.models import Account, Base
from app.security import hash_password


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


# --- Лабораторна 5: акаунти та заголовки авторизації для тестів -------------


def create_account(
    SessionFactory,
    *,
    email: str,
    role: str = "user",
    password: str = "password123",
    full_name: str | None = None,
) -> dict:
    """Створює акаунт напряму в БД (хеш — як у справжній реєстрації)."""
    with SessionFactory() as session:
        account = Account(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
        )
        session.add(account)
        session.commit()
        return {"id": account.id, "email": account.email, "role": account.role}


def login_headers(client: TestClient, email: str, password: str = "password123") -> dict:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def admin_account(SessionFactory) -> dict:
    return create_account(SessionFactory, email="admin@test.local", role="admin")


@pytest.fixture()
def employee_account(SessionFactory) -> dict:
    return create_account(SessionFactory, email="employee@test.local", role="employee")


@pytest.fixture()
def customer_account(SessionFactory) -> dict:
    return create_account(SessionFactory, email="customer1@test.local", role="user")


@pytest.fixture()
def customer2_account(SessionFactory) -> dict:
    return create_account(SessionFactory, email="customer2@test.local", role="user")


@pytest.fixture()
def admin_headers(client, admin_account) -> dict:
    return login_headers(client, admin_account["email"])


@pytest.fixture()
def employee_headers(client, employee_account) -> dict:
    return login_headers(client, employee_account["email"])


@pytest.fixture()
def customer_headers(client, customer_account) -> dict:
    return login_headers(client, customer_account["email"])


@pytest.fixture()
def customer2_headers(client, customer2_account) -> dict:
    return login_headers(client, customer2_account["email"])
