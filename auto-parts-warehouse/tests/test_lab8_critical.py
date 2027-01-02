"""Лабораторна 8: наскрізні та межові тести критичного шляху (варіант 2).

Критичний шлях складу автозапчастин — операції, помилка в яких коштує
реальних грошей/товару або ламає ізоляцію клієнтів:

1. **Видача деталі зі залишку** — атомарне списання; помилка = зайва/загублена
   одиниця на складі або гонка (oversell).
2. **Повернення на склад** — зворотна операція; помилка = залишок «роздуто»
   подвійним поверненням або не відновлено.
3. **Списання** — кількість на деталі після видачі/повернення/видалення заявки
   має сходитися до одиниці; саме через залишок (а не код відповіді) видно
   більшість регресій.
4. **Доступ замовника до чужої заявки** — ізоляція власника в SQL (лабораторна 5);
   помилка = чужа заявка прочитана/повернута/видалена.

Структура набору (вимоги лабораторної 8):
* ≥6 наскрізних (E2E) тестів критичного шляху — секція E2E;
* 4 параметризовані пари меж — секція Boundary;
* 3 перехресні тести прав доступу (+1 рольовий) — секція Cross;
* 1 тест таймауту підміненої зовнішньої межі (БД) — Timeout;
* 1 тест міграцій із `alembic check` — Migrations.

Усі тести йдуть через базові фікстури каркасу (tests/conftest.py):
окрема тестова БД (`engine`), клієнт (`client`), ролі (`*_headers`).
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

from app.repositories.parts import PartRepository
from tests.conftest import login_headers

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROBLEM_SUFFIX = "/problems/"


def _sku(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6].upper()}"


def _make_part(client, headers, *, quantity: int = 10, unit: str = "шт") -> dict:
    resp = client.post(
        "/admin/parts",
        headers=headers,
        json={
            "sku": _sku("LAB8"),
            "name": "Деталь критичного шляху",
            "category": "Тест",
            "manufacturer": "Тестовий завод",
            "condition": "new",
            "quantity_available": quantity,
            "unit": unit,
            "minimum_stock": 0,
            "unit_price": "100.00",
            "attributes": {},
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _make_workshop(client, headers) -> dict:
    resp = client.post(
        "/admin/workshops",
        headers=headers,
        json={"code": _sku("W"), "name": "Цех критичного шляху", "is_active": True},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _post_issue(client, headers, part_id: int, workshop_id: int, quantity: int, **extra):
    payload = {"part_id": part_id, "workshop_id": workshop_id, "quantity": quantity}
    payload.update(extra)
    return client.post("/issues", headers=headers, json=payload)


def _issue_ok(client, headers, part_id: int, workshop_id: int, quantity: int = 1, **extra) -> dict:
    resp = _post_issue(client, headers, part_id, workshop_id, quantity, **extra)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _stock(client, headers, part_id: int) -> int:
    resp = client.get(f"/parts/{part_id}", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["quantity_available"]


def _assert_problem(resp, status: int, suffix: str) -> dict:
    assert resp.status_code == status, resp.text
    assert resp.headers["content-type"].startswith("application/problem+json")
    body = resp.json()
    assert body["status"] == status
    assert body["type"].endswith(PROBLEM_SUFFIX + suffix), body
    assert body.get("request_id")
    return body


# === E2E: критичний шлях наскрізно через маршрути =================================


def test_e2e_issue_decrements_stock_and_is_visible(
    client, admin_headers, employee_headers
):
    """Видача: залишок зменшено рівно на quantity, заявка видима з деталями."""
    part = _make_part(client, admin_headers, quantity=10)
    workshop = _make_workshop(client, admin_headers)

    issue = _issue_ok(client, employee_headers, part["id"], workshop["id"], quantity=2)

    assert _stock(client, employee_headers, part["id"]) == 8
    assert issue["part"]["sku"] == part["sku"]
    assert issue["workshop"]["id"] == workshop["id"]
    assert issue["returned_at"] is None

    listed = client.get(f"/issues?part_id={part['id']}", headers=employee_headers)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [issue["id"]]


def test_e2e_return_restores_stock_and_closes_issue(
    client, admin_headers, employee_headers
):
    """Повернення: залишок відновлено, заявка перейшла в returned."""
    part = _make_part(client, admin_headers, quantity=5)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, employee_headers, part["id"], workshop["id"], quantity=3)
    assert _stock(client, employee_headers, part["id"]) == 2

    returned = client.post(f"/issues/{issue['id']}/return", headers=employee_headers, json={})
    assert returned.status_code == 200, returned.text
    assert returned.json()["returned_at"] is not None
    assert _stock(client, employee_headers, part["id"]) == 5

    open_list = client.get("/issues?status=open", headers=employee_headers).json()
    returned_list = client.get("/issues?status=returned", headers=employee_headers).json()
    assert issue["id"] not in {row["id"] for row in open_list}
    assert issue["id"] in {row["id"] for row in returned_list}


def test_e2e_delete_open_issue_returns_stock_to_warehouse(
    client, admin_headers, employee_headers
):
    """Списання навпаки: видалення незавершеної видачі повертає одиниці."""
    part = _make_part(client, admin_headers, quantity=4)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, employee_headers, part["id"], workshop["id"], quantity=4)
    assert _stock(client, employee_headers, part["id"]) == 0

    deleted = client.delete(f"/issues/{issue['id']}", headers=employee_headers)
    assert deleted.status_code == 204, deleted.text
    assert _stock(client, employee_headers, part["id"]) == 4

    gone = client.get(f"/issues/{issue['id']}", headers=employee_headers)
    _assert_problem(gone, 404, "not-found")


def test_e2e_customer_issue_is_forced_to_self_even_if_owner_spoofed(
    client, admin_headers, customer_headers, customer_account, admin_account
):
    """Замовник не може створити заявку «на іншого»: owner_id форситься в себе."""
    part = _make_part(client, admin_headers, quantity=3)
    workshop = _make_workshop(client, admin_headers)

    issue = _issue_ok(
        client,
        customer_headers,
        part["id"],
        workshop["id"],
        quantity=1,
        owner_id=admin_account["id"],  # спроба підміни власника
    )
    assert issue["owner_id"] == customer_account["id"]

    own = client.get("/issues", headers=customer_headers).json()
    assert issue["id"] in {row["id"] for row in own}


def test_e2e_insufficient_stock_rejected_without_side_effects(
    client, admin_headers, employee_headers
):
    """Понад залишок: 409 із власними полями, залишок і заявки незмінні."""
    part = _make_part(client, admin_headers, quantity=2)
    workshop = _make_workshop(client, admin_headers)

    resp = _post_issue(client, employee_headers, part["id"], workshop["id"], quantity=5)
    body = _assert_problem(resp, 409, "insufficient-stock")
    assert body["part_id"] == part["id"]
    assert body["requested_quantity"] == 5
    assert body["available_quantity"] == 2

    assert _stock(client, employee_headers, part["id"]) == 2
    assert client.get(f"/issues?part_id={part['id']}", headers=employee_headers).json() == []


def test_e2e_double_return_rejected_without_double_restore(
    client, admin_headers, employee_headers
):
    """Повторне повернення: 409, а залишок відновлено рівно один раз."""
    part = _make_part(client, admin_headers, quantity=6)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, employee_headers, part["id"], workshop["id"], quantity=2)

    first = client.post(f"/issues/{issue['id']}/return", headers=employee_headers, json={})
    assert first.status_code == 200, first.text
    assert _stock(client, employee_headers, part["id"]) == 6

    second = client.post(f"/issues/{issue['id']}/return", headers=employee_headers, json={})
    body = _assert_problem(second, 409, "issue-already-completed")
    assert body["issue_id"] == issue["id"]
    assert _stock(client, employee_headers, part["id"]) == 6


def test_e2e_register_login_issue_return_logout_chain(client, admin_headers):
    """Повний ланцюг нового замовника: реєстрація → вхід → видача → повернення → logout → 401."""
    part = _make_part(client, admin_headers, quantity=2)
    workshop = _make_workshop(client, admin_headers)
    email = f"chain-{uuid.uuid4().hex[:8]}@example.com"

    registered = client.post(
        "/auth/register", json={"email": email, "password": "password123"}
    )
    assert registered.status_code == 201, registered.text

    login = client.post("/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200, login.text
    tokens = login.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == email

    issue = _issue_ok(client, headers, part["id"], workshop["id"], quantity=1)
    returned = client.post(f"/issues/{issue['id']}/return", headers=headers, json={})
    assert returned.status_code == 200, returned.text

    logout = client.post(
        "/auth/logout", headers=headers, json={"refresh_token": tokens["refresh_token"]}
    )
    assert logout.status_code == 204, logout.text

    after = client.get("/auth/me", headers=headers)
    _assert_problem(after, 401, "unauthorized")


# === Boundary: параметризовані пари меж ==========================================


@pytest.mark.parametrize(
    "available,requested,expected_status,expected_stock",
    [
        (5, 5, 201, 0),   # рівно залишок — межа успіху
        (5, 6, 409, 5),   # на одиницю понад залишок — межа відмови
        (1, 1, 201, 0),
        (1, 2, 409, 1),
    ],
)
def test_boundary_requested_quantity_vs_available_stock(
    client, admin_headers, employee_headers, available, requested, expected_status, expected_stock
):
    part = _make_part(client, admin_headers, quantity=available)
    workshop = _make_workshop(client, admin_headers)

    resp = _post_issue(client, employee_headers, part["id"], workshop["id"], requested)
    assert resp.status_code == expected_status, resp.text
    assert _stock(client, employee_headers, part["id"]) == expected_stock


@pytest.mark.parametrize(
    "quantity,expected_status",
    [
        (1, 201),    # мінімально дозволена кількість
        (0, 422),    # межа: нуль заборонено
        (-1, 422),   # під межею
    ],
)
def test_boundary_issue_quantity_must_be_positive(
    client, admin_headers, employee_headers, quantity, expected_status
):
    part = _make_part(client, admin_headers, quantity=10)
    workshop = _make_workshop(client, admin_headers)

    resp = _post_issue(client, employee_headers, part["id"], workshop["id"], quantity)
    assert resp.status_code == expected_status, resp.text
    if expected_status == 422:
        assert resp.json()["errors"][0]["field"] == "quantity"


@pytest.mark.parametrize(
    "limit,expected_status,expected_len",
    [
        (1, 200, 1),        # мінімальна сторінка
        (1000, 200, 3),     # максимальна межа limit — дозволена
        (0, 422, None),     # під межею
        (1001, 422, None),  # над межею
    ],
)
def test_boundary_pagination_limit(
    client, admin_headers, employee_headers, limit, expected_status, expected_len
):
    for _ in range(3):
        _make_part(client, admin_headers, quantity=1)

    resp = client.get(f"/parts?limit={limit}", headers=employee_headers)
    assert resp.status_code == expected_status, resp.text
    if expected_len is not None:
        assert len(resp.json()) == expected_len


@pytest.mark.parametrize(
    "offset_seconds,expected_status",
    [
        (0, 200),    # повернення рівно в момент видачі — дозволено
        (-1, 422),   # на секунду раніше видачі — заборонено
    ],
)
def test_boundary_return_at_not_before_issue(
    client, admin_headers, employee_headers, offset_seconds, expected_status
):
    part = _make_part(client, admin_headers, quantity=3)
    workshop = _make_workshop(client, admin_headers)
    issued_at = datetime(2027, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    issue = _issue_ok(
        client,
        employee_headers,
        part["id"],
        workshop["id"],
        quantity=1,
        issued_at=issued_at.isoformat(),
    )
    returned_at = (issued_at + timedelta(seconds=offset_seconds)).isoformat()

    resp = client.post(
        f"/issues/{issue['id']}/return",
        headers=employee_headers,
        json={"returned_at": returned_at},
    )
    assert resp.status_code == expected_status, resp.text
    if expected_status == 422:
        body = _assert_problem(resp, 422, "validation-error")
        assert body["errors"][0]["field"] == "returned_at"


# === Cross: права доступу (чужа заявка замовника) =================================


def test_cross_customer_cannot_read_others_issue(
    client, admin_headers, customer_headers, customer2_headers
):
    part = _make_part(client, admin_headers, quantity=5)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, customer_headers, part["id"], workshop["id"], quantity=1)

    resp = client.get(f"/issues/{issue['id']}", headers=customer2_headers)
    _assert_problem(resp, 404, "not-found")  # не 403: існування не розкриваємо

    listed = client.get("/issues", headers=customer2_headers).json()
    assert issue["id"] not in {row["id"] for row in listed}


def test_cross_customer_cannot_return_others_issue(
    client, admin_headers, employee_headers, customer_headers, customer2_headers
):
    part = _make_part(client, admin_headers, quantity=5)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, customer_headers, part["id"], workshop["id"], quantity=2)
    assert _stock(client, employee_headers, part["id"]) == 3

    resp = client.post(f"/issues/{issue['id']}/return", headers=customer2_headers, json={})
    _assert_problem(resp, 404, "not-found")

    # Без змін: залишок той самий, заявка ще відкрита для власника.
    assert _stock(client, employee_headers, part["id"]) == 3
    own = client.get(f"/issues/{issue['id']}", headers=customer_headers)
    assert own.status_code == 200 and own.json()["returned_at"] is None


def test_cross_customer_cannot_patch_or_delete_others_issue(
    client, admin_headers, customer_headers, customer2_headers
):
    part = _make_part(client, admin_headers, quantity=5)
    workshop = _make_workshop(client, admin_headers)
    issue = _issue_ok(client, customer_headers, part["id"], workshop["id"], quantity=1)

    patch = client.patch(
        f"/issues/{issue['id']}", headers=customer2_headers, json={"notes": "чужа правка"}
    )
    _assert_problem(patch, 404, "not-found")

    delete = client.delete(f"/issues/{issue['id']}", headers=customer2_headers)
    _assert_problem(delete, 404, "not-found")

    own = client.get(f"/issues/{issue['id']}", headers=customer_headers)
    assert own.status_code == 200 and own.json()["notes"] is None


def test_cross_customer_and_employee_forbidden_on_admin_routes(
    client, customer_headers, employee_headers
):
    """Рольова межа: admin-маршрути закриті на рівні роутера — 403 Problem."""
    payload = {
        "sku": _sku("FORBID"),
        "name": "Заборонена деталь",
        "category": "Тест",
        "manufacturer": "Тест",
        "quantity_available": 1,
        "attributes": {},
    }
    resp = client.post("/admin/parts", headers=customer_headers, json=payload)
    _assert_problem(resp, 403, "forbidden")

    resp = client.get("/admin/users", headers=employee_headers)
    _assert_problem(resp, 403, "forbidden")


# === Timeout: підмінена зовнішня межа (БД) =======================================


def test_timeout_of_substituted_database_boundary_returns_503(
    client, employee_headers, monkeypatch
):
    """Зовнішня межа (БД) «висіла» й впала за таймаутом → 503 Problem + Retry-After.

    Підміна на рівні репозиторію: OperationalError із текстом таймауту БД,
    як віддав би справжній драйвер. Клієнт має отримати передбачувану,
    а не завислу/500 відповідь — і жодного traceback у тілі.
    """

    def hanging_get_by_id(self, part_id):
        raise OperationalError(
            "SELECT parts.id ... WHERE parts.id = %(id)s",
            {"id": part_id},
            Exception("canceling statement due to statement timeout"),
        )

    monkeypatch.setattr(PartRepository, "get_by_id", hanging_get_by_id)

    resp = client.get("/parts/1", headers=employee_headers)
    body = _assert_problem(resp, 503, "service-unavailable")
    assert resp.headers["retry-after"] == "5"
    assert body["retry_after"] == 5
    assert "traceback" not in resp.text.lower()
    assert "canceling statement" not in resp.text  # внутрішня деталь БД не світиться


# === Migrations: alembic check ====================================================


def test_alembic_check_reports_no_model_drift_after_upgrade(tmp_path):
    """Міграції + `alembic check`: після upgrade head до БД моделі SQLAlchemy
    не пропонують жодних нових операцій (схема й моделі не роз'їхалися)."""
    db_path = tmp_path / "checked.db"
    env = dict(os.environ)
    env["DATABASE_URL"] = "sqlite:///" + str(db_path).replace("\\", "/")

    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert upgrade.returncode == 0, upgrade.stderr

    check = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert check.returncode == 0, check.stderr + check.stdout
    assert "No new upgrade operations detected" in check.stdout
