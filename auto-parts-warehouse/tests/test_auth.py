"""Лабораторна 5: реєстрація/токени/ролі та перехресні тести власника.

Мінімум за умовою — 8 тестів, із них 4 перехресні (другий замовник
не отримує об'єкт першого на читанні, зміні, видаленні та у вибірці) —
у цьому файлі їх 4 окремих плюс додаткові перевірки доступу.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Account
from app.security import verify_password


def login(client, email: str, password: str = "password123") -> dict:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def warehouse(client, admin_headers):
    """Деталь (запас 5) і цех, створені адміністратором через /admin."""
    part = client.post(
        "/admin/parts",
        headers=admin_headers,
        json={
            "sku": "LAB5-001",
            "name": "Деталь лабораторної 5",
            "category": "engine",
            "manufacturer": "Bosch",
            "condition": "new",
            "quantity_available": 5,
            "minimum_stock": 0,
        },
    )
    assert part.status_code == 201, part.text
    workshop = client.post(
        "/admin/workshops",
        headers=admin_headers,
        json={"code": "WH-L5", "name": "Цех лабораторної 5"},
    )
    assert workshop.status_code == 201, workshop.text
    return part.json(), workshop.json()


def make_issue(client, headers, warehouse, quantity: int = 1) -> dict:
    part, workshop = warehouse
    response = client.post(
        "/issues",
        headers=headers,
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": quantity},
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- Реєстрація, хеш пароля, логін -------------------------------------------


def test_register_hashes_password_and_forces_user_role(client, SessionFactory):
    response = client.post(
        "/auth/register",
        json={
            "email": "New.User@Example.com",
            "password": "secret123",
            "full_name": "Новий Замовник",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "new.user@example.com"  # нормалізовано до lower-case
    assert body["role"] == "user"
    assert "password" not in body and "password_hash" not in body

    with SessionFactory() as session:
        account = session.scalar(select(Account).where(Account.email == "new.user@example.com"))
    assert account is not None
    assert account.password_hash.startswith("pbkdf2_sha256$600000$")
    assert "secret123" not in account.password_hash
    assert verify_password("secret123", account.password_hash)
    assert not verify_password("wrong-password", account.password_hash)


def test_register_duplicate_email_conflict(client, customer_account):
    response = client.post(
        "/auth/register",
        json={"email": customer_account["email"], "password": "another123"},
    )
    assert response.status_code == 409


def test_login_wrong_password_401(client, customer_account):
    response = client.post(
        "/auth/login",
        json={"email": customer_account["email"], "password": "not-the-password"},
    )
    assert response.status_code == 401


def test_login_me_and_refresh_rotation(client, customer_account):
    pair = login(client, customer_account["email"])
    assert pair["token_type"] == "bearer" and pair["access_token"] and pair["refresh_token"]

    me = client.get("/auth/me", headers=bearer(pair["access_token"]))
    assert me.status_code == 200, me.text
    assert me.json()["email"] == customer_account["email"]
    assert me.json()["role"] == "user"

    refreshed = client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    new_pair = refreshed.json()
    assert new_pair["refresh_token"] != pair["refresh_token"]

    # Старий refresh після ротації відкликано, новий працює.
    reused = client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert reused.status_code == 401
    me2 = client.get("/auth/me", headers=bearer(new_pair["access_token"]))
    assert me2.status_code == 200


def test_logout_revokes_access_and_refresh_tokens(client, customer_account):
    pair = login(client, customer_account["email"])
    out = client.post(
        "/auth/logout",
        headers=bearer(pair["access_token"]),
        json={"refresh_token": pair["refresh_token"]},
    )
    assert out.status_code == 204

    assert client.get("/auth/me", headers=bearer(pair["access_token"])).status_code == 401
    assert (
        client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code
        == 401
    )


def test_refresh_token_cannot_be_used_as_access_token(client, customer_account):
    pair = login(client, customer_account["email"])
    assert client.get("/auth/me", headers=bearer(pair["refresh_token"])).status_code == 401


def test_protected_routes_require_authentication(client):
    for path in ("/parts", "/workshops", "/issues", "/stats/summary", "/auth/me"):
        assert client.get(path).status_code == 401, path
    assert client.get("/admin/users").status_code == 401


# --- Ролі ---------------------------------------------------------------------


def test_customer_and_employee_cannot_manage_nomenclature_but_admin_can(
    client, warehouse, customer_headers, employee_headers, admin_headers
):
    part, _workshop = warehouse
    payload = {"sku": "LAB5-403", "name": "Заборонена деталь", "category": "engine",
               "manufacturer": "Bosch", "quantity_available": 1}
    assert client.post("/admin/parts", headers=customer_headers, json=payload).status_code == 403
    assert client.post("/admin/parts", headers=employee_headers, json=payload).status_code == 403

    created = client.post("/admin/parts", headers=admin_headers, json=payload)
    assert created.status_code == 201, created.text
    new_part_id = created.json()["id"]

    # Адміністратор редагує і видаляє номенклатуру.
    patched = client.patch(
        f"/admin/parts/{new_part_id}", headers=admin_headers, json={"name": "Перейменована"}
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["name"] == "Перейменована"
    assert (
        client.patch(
            f"/admin/parts/{new_part_id}", headers=customer_headers, json={"name": "Хак"}
        ).status_code
        == 403
    )
    assert client.delete(
        f"/admin/parts/{new_part_id}", headers=admin_headers
    ).status_code == 204
    assert client.get(f"/parts/{new_part_id}", headers=admin_headers).status_code == 404
    assert part["id"] != new_part_id


def test_admin_can_create_employee_account(client, admin_headers, customer_headers):
    created = client.post(
        "/admin/users",
        headers=admin_headers,
        json={
            "email": "storekeeper2@test.local",
            "password": "password123",
            "role": "employee",
            "full_name": "Другий комірник",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "employee"

    pair = login(client, "storekeeper2@test.local")
    me = client.get("/auth/me", headers=bearer(pair["access_token"]))
    assert me.json()["role"] == "employee"

    forbidden = client.post(
        "/admin/users",
        headers=customer_headers,
        json={"email": "x@test.local", "password": "password123", "role": "admin"},
    )
    assert forbidden.status_code == 403


def test_stats_only_for_employee_and_admin(
    client, customer_headers, employee_headers, admin_headers
):
    assert client.get("/stats/summary", headers=customer_headers).status_code == 403
    assert client.get("/stats/summary", headers=employee_headers).status_code == 200
    assert client.get("/stats/summary", headers=admin_headers).status_code == 200


def test_invalid_role_rejected_by_named_check(db_session):
    db_session.add(
        Account(email="bad@test.local", password_hash="x", role="superuser")
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


# --- Видимість за ролями --------------------------------------------------------


def test_employee_sees_all_issues_customer_only_own(
    client, warehouse, customer_headers, customer2_headers, employee_headers
):
    mine = make_issue(client, customer_headers, warehouse)
    theirs = make_issue(client, customer2_headers, warehouse)

    employee_ids = {
        row["id"] for row in client.get("/issues", headers=employee_headers).json()
    }
    assert {mine["id"], theirs["id"]} <= employee_ids
    assert mine["owner_id"] != theirs["owner_id"]

    mine_ids = {row["id"] for row in client.get("/issues", headers=customer_headers).json()}
    assert mine_ids == {mine["id"]}


# --- Чотири перехресні тести ( умова лабораторної) -------------------------------


def test_cross_user_cannot_read_another_issue(
    client, warehouse, customer_headers, customer2_headers, employee_headers
):
    issue = make_issue(client, customer_headers, warehouse)
    assert client.get(f"/issues/{issue['id']}", headers=customer2_headers).status_code == 404
    assert client.get(f"/issues/{issue['id']}", headers=customer_headers).status_code == 200
    assert client.get(f"/issues/{issue['id']}", headers=employee_headers).status_code == 200


def test_cross_user_cannot_update_another_issue(
    client, warehouse, customer_headers, customer2_headers
):
    issue = make_issue(client, customer_headers, warehouse)
    response = client.patch(
        f"/issues/{issue['id']}",
        headers=customer2_headers,
        json={"notes": "чужа примітка"},
    )
    assert response.status_code == 404
    after = client.get(f"/issues/{issue['id']}", headers=customer_headers)
    assert after.status_code == 200
    assert after.json()["notes"] != "чужа примітка"


def test_cross_user_cannot_delete_another_issue(
    client, warehouse, customer_headers, customer2_headers
):
    part, _workshop = warehouse
    issue = make_issue(client, customer_headers, warehouse, quantity=2)
    stock_before = client.get(
        f"/parts/{part['id']}", headers=customer_headers
    ).json()["quantity_available"]

    assert client.delete(f"/issues/{issue['id']}", headers=customer2_headers).status_code == 404

    # Об'єкт першого користувача живий, запас не змінився.
    assert client.get(f"/issues/{issue['id']}", headers=customer_headers).status_code == 200
    stock_after = client.get(
        f"/parts/{part['id']}", headers=customer_headers
    ).json()["quantity_available"]
    assert stock_after == stock_before


def test_cross_user_issue_absent_from_collection(
    client, warehouse, customer_headers, customer2_headers
):
    mine = make_issue(client, customer_headers, warehouse)
    theirs = make_issue(client, customer2_headers, warehouse)

    customer1_ids = {
        row["id"] for row in client.get("/issues", headers=customer_headers).json()
    }
    customer2_ids = {
        row["id"] for row in client.get("/issues", headers=customer2_headers).json()
    }
    assert customer1_ids == {mine["id"]}
    assert customer2_ids == {theirs["id"]}
    assert mine["id"] not in customer2_ids


# --- Додатково: повернення лише своєї заявки та видалення власником --------------


def test_cross_user_cannot_return_another_issue(
    client, warehouse, customer_headers, customer2_headers
):
    issue = make_issue(client, customer_headers, warehouse)
    assert (
        client.post(f"/issues/{issue['id']}/return", headers=customer2_headers, json={}).status_code
        == 404
    )
    returned = client.post(
        f"/issues/{issue['id']}/return", headers=customer_headers, json={}
    )
    assert returned.status_code == 200, returned.text


def test_owner_delete_open_issue_restores_stock(
    client, warehouse, customer_headers
):
    part, _workshop = warehouse
    issue = make_issue(client, customer_headers, warehouse, quantity=2)
    assert client.get(f"/parts/{part['id']}", headers=customer_headers).json()[
        "quantity_available"
    ] == 3

    assert client.delete(f"/issues/{issue['id']}", headers=customer_headers).status_code == 204
    assert client.get(f"/issues/{issue['id']}", headers=customer_headers).status_code == 404
    assert client.get(f"/parts/{part['id']}", headers=customer_headers).json()[
        "quantity_available"
    ] == 5
