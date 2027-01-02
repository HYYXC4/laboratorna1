"""API після лабораторної 5: маршрути закрито, номенклатуру редагує admin.

CRUD, фільтри-колонки, видача/повернення, помилки 404/409 — тепер усе
з заголовком Authorization; деталь і цех створює адміністратор через
/admin/*, заявки — замовник через /issues.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture()
def part_and_workshop(client, admin_headers):
    part = client.post(
        "/admin/parts",
        headers=admin_headers,
        json={
            "sku": "BRK-0001",
            "name": "Гальмівна колодка Bosch",
            "category": "brakes",
            "manufacturer": "Bosch",
            "condition": "new",
            "quantity_available": 5,
            "minimum_stock": 1,
            "unit_price": "1200.50",
            "attributes": {"warranty_months": 24},
        },
    )
    assert part.status_code == 201, part.text
    workshop = client.post(
        "/admin/workshops",
        headers=admin_headers,
        json={"code": "WH-01", "name": "Цех №1", "responsible_person": "Марія Коваленко"},
    )
    assert workshop.status_code == 201, workshop.text
    return part.json(), workshop.json()


def test_create_part_duplicate_sku_conflict(client, part_and_workshop, admin_headers):
    part, _ = part_and_workshop
    response = client.post(
        "/admin/parts",
        headers=admin_headers,
        json={
            "sku": part["sku"],
            "name": "Дублікат",
            "category": "brakes",
            "manufacturer": "Bosch",
            "quantity_available": 1,
        },
    )
    assert response.status_code == 409


def test_issue_and_return_flow_adjusts_stock(client, part_and_workshop, customer_headers):
    part, workshop = part_and_workshop

    issued = client.post(
        "/issues",
        headers=customer_headers,
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 2},
    )
    assert issued.status_code == 201, issued.text
    body = issued.json()
    assert body["part"]["sku"] == "BRK-0001"  # вкладена деталь у відповіді
    assert body["workshop"]["code"] == "WH-01"
    assert body["returned_at"] is None
    assert body["owner_id"] is not None  # заявка належить замовнику-автору

    after_issue = client.get(f"/parts/{part['id']}", headers=customer_headers)
    assert after_issue.json()["quantity_available"] == 3

    returned = client.post(
        f"/issues/{body['id']}/return", headers=customer_headers, json={}
    )
    assert returned.status_code == 200, returned.text
    assert returned.json()["returned_at"] is not None

    after_return = client.get(f"/parts/{part['id']}", headers=customer_headers)
    assert after_return.json()["quantity_available"] == 5

    again = client.post(f"/issues/{body['id']}/return", headers=customer_headers, json={})
    assert again.status_code == 409  # друге повернення тієї самої видачі заборонене


def test_issue_insufficient_stock_conflict(client, part_and_workshop, customer_headers):
    part, workshop = part_and_workshop
    response = client.post(
        "/issues",
        headers=customer_headers,
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 99},
    )
    assert response.status_code == 409
    # Запаc не змінився і жодної «фантомної» видачі не створено.
    assert client.get(f"/parts/{part['id']}", headers=customer_headers).json()[
        "quantity_available"
    ] == 5
    assert client.get("/issues", headers=customer_headers).json() == []


def test_issue_unknown_entities_404(client, part_and_workshop, customer_headers):
    _, workshop = part_and_workshop
    assert (
        client.post(
            "/issues",
            headers=customer_headers,
            json={"part_id": 99999, "workshop_id": workshop["id"], "quantity": 1},
        ).status_code
        == 404
    )
    assert client.get("/parts/99999", headers=customer_headers).status_code == 404
    assert (
        client.post("/issues/99999/return", headers=customer_headers, json={}).status_code == 404
    )


def test_part_filters_match_columns(client, part_and_workshop, admin_headers, customer_headers):
    created = client.post(
        "/admin/parts",
        headers=admin_headers,
        json={
            "sku": "ENG-0007",
            "name": "Фільтр масляний",
            "category": "engine",
            "manufacturer": "Mahle",
            "condition": "used",
            "quantity_available": 0,
            "minimum_stock": 3,
        },
    )
    assert created.status_code == 201, created.text
    brakes = client.get("/parts", headers=customer_headers, params={"category": "brakes"}).json()
    assert [p["sku"] for p in brakes] == ["BRK-0001"]

    used = client.get("/parts", headers=customer_headers, params={"condition": "used"}).json()
    assert [p["sku"] for p in used] == ["ENG-0007"]

    low = client.get("/parts", headers=customer_headers, params={"low_stock_only": True}).json()
    assert [p["sku"] for p in low] == ["ENG-0007"]  # 0 <= minimum_stock=3

    enough = client.get("/parts", headers=customer_headers, params={"min_quantity": 5}).json()
    assert [p["sku"] for p in enough] == ["BRK-0001"]

    search = client.get("/parts", headers=customer_headers, params={"search": "масляний"}).json()
    assert [p["sku"] for p in search] == ["ENG-0007"]


def test_issue_filters_match_columns(client, part_and_workshop, customer_headers):
    part, workshop = part_and_workshop
    past = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    old = client.post(
        "/issues",
        headers=customer_headers,
        json={
            "part_id": part["id"],
            "workshop_id": workshop["id"],
            "quantity": 1,
            "issued_at": past,
        },
    ).json()
    client.post(
        "/issues",
        headers=customer_headers,
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 1},
    )

    open_only = client.get(
        "/issues", headers=customer_headers, params={"status": "open"}
    ).json()
    assert len(open_only) == 2
    assert client.get("/issues", headers=customer_headers, params={"status": "returned"}).json() == []

    by_part = client.get(
        "/issues", headers=customer_headers, params={"part_id": part["id"]}
    ).json()
    assert len(by_part) == 2
    by_workshop = client.get(
        "/issues", headers=customer_headers, params={"workshop_id": workshop["id"]}
    ).json()
    assert len(by_workshop) == 2

    since = client.get(
        "/issues", headers=customer_headers, params={"issued_from": past}
    ).json()
    assert {row["id"] for row in since} == {old["id"], by_part[1]["id"]} or len(since) == 2
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert client.get("/issues", headers=customer_headers, params={"issued_from": future}).json() == []


def test_no_jsonb_filters_in_openapi(client):
    """Жоден параметр API не звертається до ключів JSONB-колонки attributes."""
    paths = client.get("/openapi.json").json()["paths"]
    for route in ("/parts", "/workshops", "/issues"):
        params = {p["name"] for p in paths[route]["get"]["parameters"]}
        assert not any(name.startswith("attributes") for name in params), params


def test_summary(client, part_and_workshop, customer_headers, admin_headers):
    part, workshop = part_and_workshop
    client.post(
        "/issues",
        headers=customer_headers,
        json={"part_id": part["id"], "workshop_id": workshop["id"], "quantity": 1},
    )
    summary = client.get("/stats/summary", headers=admin_headers).json()
    assert summary["parts_count"] == 1
    assert summary["workshops_count"] == 1
    assert summary["issues_count"] == 1
    assert summary["open_issues_count"] == 1
    assert summary["total_units_available"] == 4
