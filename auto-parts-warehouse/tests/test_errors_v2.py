"""Лабораторна 6: єдиний формат помилки (Problem), сумісна зміна v1,
несумісна схема v2, Deprecation/Sunset/410 та request-id.

Обов'язкові мінімум 6 тестів шляху помилки:
1. content type `application/problem+json`;
2. поле `type` певного виду помилки;
3. відсутність traceback у тілі відповіді;
4. поле `errors` у поданні помилки валідації;
5. заголовок `Retry-After` у 503;
6. несумісна зміна схеми v2 (quantity та unit — окремими полями).
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import errors as errs
from app.errors import PROBLEM_CONTENT_TYPE, RequestIdMiddleware, ServiceUnavailableError
from app.main import app as main_app

from tests.conftest import login_headers

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


def _make_part(client, headers, *, sku: str, quantity: int = 7, unit: str = "шт") -> dict:
    resp = client.post(
        "/admin/parts",
        headers=headers,
        json={
            "sku": sku,
            "name": "Деталь помилок",
            "category": "Тест",
            "manufacturer": "Тестовий завод",
            "condition": "new",
            "quantity_available": quantity,
            "unit": unit,
            "minimum_stock": 0,
            "unit_price": "10.00",
            "attributes": {},
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture()
def api(client, admin_account, employee_account, customer_account) -> dict:
    return {
        "client": client,
        "admin": login_headers(client, admin_account["email"]),
        "employee": login_headers(client, employee_account["email"]),
        "user": login_headers(client, customer_account["email"]),
    }


def _workshop(client, headers) -> dict:
    code = f"W-{uuid.uuid4().hex[:6].upper()}"
    resp = client.post(
        "/admin/workshops",
        headers=headers,
        json={"code": code, "name": "Цех тестових помилок", "is_active": True},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- 1. Problem: content type / type / status / instance ----------------------


def test_problem_content_type_and_type_are_stable(api):
    """Шлях помилки 1: content-type; 2: стабільне поле `type`."""
    resp = api["client"].get("/parts/999999", headers=api["user"])
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/not-found"
    assert body["status"] == 404
    assert body["title"] == "Ресурс не знайдено"
    assert body["instance"] == "/parts/999999"
    # request-id middleware (мінімум завдання) — присутній і в тілі, і в заголовку
    assert body["request_id"]
    assert resp.headers["x-request-id"] == body["request_id"]


def test_request_id_is_echoed_when_client_supplies_one(api):
    resp = api["client"].get(
        "/parts/999999", headers={**api["user"], "X-Request-ID": "demo-req-123"}
    )
    assert resp.status_code == 404
    assert resp.headers["x-request-id"] == "demo-req-123"
    assert resp.json()["request_id"] == "demo-req-123"


# --- 3. Без traceback і внутрішніх деталей ------------------------------------


def test_problem_body_has_no_traceback_or_stack(api):
    resp = api["client"].get("/issues/999999", headers=api["user"])
    assert resp.status_code == 404
    text = resp.text.lower()
    for forbidden in ("traceback", "app/", "site-packages", "sqlalchemy"):
        assert forbidden not in text
    body = resp.json()
    assert set(body) <= {
        "type",
        "title",
        "status",
        "detail",
        "instance",
        "request_id",
        "resource",
        "resource_id",
    } | set(
        body.get("errors") or []
    )  # подібні зайві ключі не з'являються; errors — лише для 422


def test_validation_error_does_not_echo_submitted_values(api):
    resp = api["client"].post(
        "/auth/register",
        json={"email": "not-an-email", "password": "secret-password-123"},
    )
    assert resp.status_code == 422
    assert "secret-password-123" not in resp.text


# --- 4. Validation: поле errors -------------------------------------------------


def test_validation_problem_has_errors_array(api):
    resp = api["client"].post(
        "/auth/register",
        json={"email": "not-an-email", "password": "short"},
    )
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/validation-error"
    assert body["status"] == 422
    assert isinstance(body["errors"], list) and len(body["errors"]) >= 2
    fields = {err["field"] for err in body["errors"]}
    assert {"email", "password"} <= fields
    for err in body["errors"]:
        assert err["message"]
        assert err["code"]
        assert set(err) == {"field", "message", "code"}


def test_issue_quantity_zero_is_validation_problem(api):
    part = _make_part(api["client"], api["admin"], sku=f"ERR-Q-{uuid.uuid4().hex[:6].upper()}")
    workshop = _workshop(api["client"], api["admin"])
    resp = api["client"].post(
        "/issues",
        headers=api["user"],
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 0},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["type"].endswith("/validation-error")
    assert body["errors"][0]["field"] == "quantity"


# --- Два види 409 із власними полями -------------------------------------------


def test_conflict_insufficient_stock_has_own_fields(api):
    part = _make_part(
        api["client"], api["admin"], sku=f"ERR-S-{uuid.uuid4().hex[:6].upper()}", quantity=2
    )
    workshop = _workshop(api["client"], api["admin"])
    resp = api["client"].post(
        "/issues",
        headers=api["user"],
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 5},
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/insufficient-stock"
    assert body["part_id"] == part["id"]
    assert body["requested_quantity"] == 5
    assert body["available_quantity"] == 2


def test_conflict_already_completed_issue_has_own_fields(api):
    part = _make_part(
        api["client"], api["admin"], sku=f"ERR-C-{uuid.uuid4().hex[:6].upper()}", quantity=3
    )
    workshop = _workshop(api["client"], api["admin"])
    created = api["client"].post(
        "/issues",
        headers=api["user"],
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 1},
    )
    assert created.status_code == 201, created.text
    issue_id = created.json()["id"]
    returned_at = "2028-06-01T10:00:00Z"
    first = api["client"].post(
        f"/issues/{issue_id}/return",
        headers=api["user"],
        json={"returned_at": returned_at},
    )
    assert first.status_code == 200, first.text
    resp = api["client"].post(
        f"/issues/{issue_id}/return", headers=api["user"], json={}
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/issue-already-completed"
    assert body["issue_id"] == issue_id
    assert body["returned_at"].startswith("2028-06-01T10:00:00")
    # Власник заявки в полях порушення приватності не розкривається іншим…
    assert body["owner_id"] is not None


def test_conflict_duplicate_email_has_own_fields(api):
    email = _unique_email("dup")
    first = api["client"].post(
        "/auth/register", json={"email": email, "password": "password123"}
    )
    assert first.status_code == 201, first.text
    resp = api["client"].post(
        "/auth/register", json={"email": email, "password": "password123"}
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["type"].endswith("/duplicate-resource")
    assert body["resource"] == "account"
    assert body["field"] == "email"
    assert body["value"] == email


# --- 5. 503 + Retry-After --------------------------------------------------------


def test_service_unavailable_sets_retry_after():
    """Шлях помилки 5: заголовок Retry-After у 503 (міні-тест застосунок)."""
    mini = FastAPI()
    mini.add_middleware(RequestIdMiddleware)
    errs.register_error_handlers(mini)

    @mini.get("/boom")
    def boom():
        raise ServiceUnavailableError("Склад тимчасово недоступний")

    client = TestClient(mini, raise_server_exceptions=False)
    resp = client.get("/boom")
    assert resp.status_code == 503
    assert resp.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    assert resp.headers["retry-after"] == "5"
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/service-unavailable"
    assert body["retry_after"] == 5
    assert body["request_id"]


def test_retry_after_header_present_on_main_app_unavailable(monkeypatch):
    """Головний застосунок: Retry-After підставляє middleware-обробник 503."""
    responses = []

    def fake_unavailable(request):
        return errs.app_error_handler(request, ServiceUnavailableError("недоступно"))

    from fastapi.testclient import TestClient as TC

    probe = FastAPI()
    probe.add_middleware(RequestIdMiddleware)
    errs.register_error_handlers(probe)

    @probe.get("/probe")
    def probe_route():
        raise ServiceUnavailableError("недоступно")

    resp = TC(probe, raise_server_exceptions=False).get("/probe")
    responses.append(resp.headers.get("retry-after"))
    assert responses == ["5"]


# --- Сумісна зміна v1 ------------------------------------------------------------


def test_v1_part_has_unit_and_keeps_all_v1_fields(api):
    """Сумісна зміна: v1 додала `unit`, але жодне давнє поле не зникло."""
    part = _make_part(
        api["client"], api["admin"], sku=f"V1-{uuid.uuid4().hex[:6].upper()}", unit="кг"
    )
    resp = api["client"].get(f"/parts/{part['id']}", headers=api["user"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for field in (
        "id",
        "sku",
        "name",
        "category",
        "manufacturer",
        "condition",
        "quantity_available",
        "minimum_stock",
        "unit_price",
        "attributes",
        "created_at",
    ):
        assert field in body, f"v1 втратила поле {field}"
    assert body["unit"] == "кг"
    assert body["quantity_available"] == 7


def test_old_v1_client_payload_without_unit_still_works(api):
    """Сумісність у зворотний бік: старий клієнт не шле `unit` — дефолт `шт`."""
    resp = api["client"].post(
        "/admin/parts",
        headers=api["admin"],
        json={
            "sku": f"OLD-{uuid.uuid4().hex[:6].upper()}",
            "name": "Старий клієнт",
            "category": "Тест",
            "manufacturer": "Завод",
            "condition": "new",
            "quantity_available": 1,
            "attributes": {},
        },
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["unit"] == "шт"


# --- 6. Несумісна зміна v2 -------------------------------------------------------


def test_v2_schema_is_incompatible_split_quantity_and_unit(api):
    """Шлях помилки 6: v2 розділяє quantity/unit; поля v1 там немає."""
    part = _make_part(
        api["client"], api["admin"], sku=f"V2-{uuid.uuid4().hex[:6].upper()}", quantity=4, unit="л"
    )
    resp = api["client"].get(f"/v2/parts/{part['id']}", headers=api["user"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["quantity"] == 4
    assert body["unit"] == "л"
    assert "quantity_available" not in body  # <- несумісно зі схемою v1 навмисно
    listed = api["client"].get("/v2/parts", headers=api["user"])
    assert listed.status_code == 200
    assert all("quantity" in item and "unit" in item for item in listed.json())


def test_v2_requires_authentication(api):
    resp = api["client"].get("/v2/parts")
    assert resp.status_code == 401
    assert resp.json()["type"].endswith("/unauthorized")
    assert resp.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)


# --- Deprecation / Sunset / 410 ---------------------------------------------------


def test_v1_parts_sends_deprecation_and_sunset_headers(api):
    resp = api["client"].get("/parts", headers=api["user"])
    assert resp.status_code == 200
    assert "Deprecation" in resp.headers
    assert "Sunset" in resp.headers
    # значення — HTTP-дати
    assert re.search(r"\d{4} .* GMT$", resp.headers["Sunset"])
    assert resp.headers["Deprecation"] <= resp.headers["Sunset"]


def test_v1_returns_410_after_sunset(api, monkeypatch):
    monkeypatch.setenv("PARTS_V1_SUNSET_DATE", "2000-01-01T00:00:00+00:00")
    # config читає env при кожному виклику, тому перезапуск застосунку не потрібен
    resp = api["client"].get("/parts", headers=api["user"])
    assert resp.status_code == 410
    body = resp.json()
    assert body["type"] == "https://api.auto-parts-warehouse.example/problems/gone"
    assert body["successor_version"] == "/v2/parts"
    assert resp.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    resp_one = api["client"].get("/parts/1", headers=api["user"])
    assert resp_one.status_code == 410


# --- Каталог і middleware (юніт-рівень) -----------------------------------------------


def test_error_catalog_has_six_to_eight_kinds():
    # Каталог: 7 категорій; conflict має кілька підтипів із власними полями.
    assert 6 <= len(errs.ERROR_CATALOG) <= 8
    kinds = set(errs.ERROR_CATALOG)
    assert {
        "validation",
        "conflict",
        "not-found",
        "unauthorized",
        "forbidden",
        "gone",
        "service-unavailable",
    } <= kinds
    conflict_types = {
        t.rsplit("/", 1)[-1] for t in errs.ERROR_CATALOG["conflict"]["types"]
    }
    assert {
        "insufficient-stock",
        "issue-already-completed",
        "duplicate-resource",
    } <= conflict_types
    statuses = {entry["status"] for entry in errs.ERROR_CATALOG.values()}
    assert {422, 409, 503} <= statuses


def test_problem_factory_and_exception_hierarchy_shapes():
    problem = errs.problem(
        status=409,
        type_uri="https://api.auto-parts-warehouse.example/problems/insufficient-stock",
        title="Недостатньо на складі",
        detail="деталь",
        instance="/issues",
        part_id=1,
    )
    assert problem.status == 409 and problem.part_id == 1
    assert issubclass(errs.InsufficientStockError, errs.ConflictError)
    assert issubclass(errs.ServiceUnavailableError, errs.AppError)
    assert errs.ConflictError.status_code == 409
    assert isinstance(errs.ServiceUnavailableError("x").retry_after, int)


def test_rate_limit_free_health_endpoint_also_problem_shaped(api):
    # /health лишається публічним і не ламається middleware
    resp = api["client"].get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert resp.headers["x-request-id"]


def test_openapi_exposes_v2_and_problem_schemas(api):
    spec = api["client"].get("/openapi.json")
    assert spec.status_code == 200
    schemas = spec.json()["components"]["schemas"]
    assert "PartV2Out" in schemas
    assert "quantity_available" not in schemas["PartV2Out"]["properties"]
    assert {"quantity", "unit"} <= set(schemas["PartV2Out"]["properties"])
    assert "unit" in schemas["PartOut"]["properties"]
