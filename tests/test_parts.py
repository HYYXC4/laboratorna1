import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio

USER = {"X-User": "valera"}
ADMIN = {"X-User": "admin"}
PARTS = "/api/v1/parts"
PART = {"sku": "brk-1042", "name": "Гальмівні колодки", "price": 850, "quantity": 4}


async def create(client: AsyncClient) -> int:
    response = await client.post(PARTS, json=PART, headers=USER)
    assert response.status_code == 201
    return response.json()["id"]


async def test_create_returns_201_and_location(client: AsyncClient) -> None:
    response = await client.post(PARTS, json=PART, headers=USER)
    assert response.status_code == 201
    assert response.headers["Location"] == f"{PARTS}/{response.json()['id']}"
    assert response.json()["sku"] == "BRK-1042"


async def test_no_internal_fields(client: AsyncClient) -> None:
    part_id = await create(client)
    body = (await client.get(f"{PARTS}/{part_id}")).json()
    assert set(body) == {"id", "sku", "name", "price", "quantity", "min_stock", "max_stock"}


async def test_limit_out_of_range(client: AsyncClient) -> None:
    assert (await client.get(PARTS, params={"limit": 0})).status_code == 422


async def test_extra_field(client: AsyncClient) -> None:
    response = await client.post(PARTS, json={**PART, "id": 99}, headers=USER)
    assert response.status_code == 422


async def test_stock_range(client: AsyncClient) -> None:
    data = {**PART, "min_stock": 10, "max_stock": 1}
    assert (await client.post(PARTS, json=data, headers=USER)).status_code == 422


async def test_unknown_id(client: AsyncClient) -> None:
    assert (await client.get(f"{PARTS}/999")).status_code == 404


async def test_no_user(client: AsyncClient) -> None:
    assert (await client.post(PARTS, json=PART)).status_code == 401


async def test_delete_needs_admin(client: AsyncClient) -> None:
    part_id = await create(client)
    assert (await client.delete(f"{PARTS}/{part_id}", headers=USER)).status_code == 403


async def test_delete(client: AsyncClient) -> None:
    part_id = await create(client)
    response = await client.delete(f"{PARTS}/{part_id}", headers=ADMIN)
    assert response.status_code == 204
    assert response.content == b""


async def test_patch_keeps_other_fields(client: AsyncClient) -> None:
    part_id = await create(client)
    response = await client.patch(f"{PARTS}/{part_id}", json={"price": 900}, headers=USER)
    assert response.status_code == 200
    assert response.json()["price"] == 900
    assert response.json()["name"] == PART["name"]
    assert response.json()["quantity"] == 4


async def test_duplicate_sku(client: AsyncClient) -> None:
    await create(client)
    assert (await client.post(PARTS, json=PART, headers=USER)).status_code == 409


async def test_delivery_adds_stock(client: AsyncClient) -> None:
    part_id = await create(client)
    supplier = await client.post(
        "/api/v1/suppliers", json={"name": "АвтоОпт", "phone": "+380501234567"}, headers=USER
    )
    delivery = {
        "part_id": part_id,
        "supplier_id": supplier.json()["id"],
        "quantity": 6,
        "unit_price": 600,
        "ordered_on": "2026-12-20",
        "delivered_on": "2026-12-24",
    }
    response = await client.post("/api/v1/deliveries", json=delivery, headers=USER)
    assert response.status_code == 201
    assert (await client.get(f"{PARTS}/{part_id}")).json()["quantity"] == 10
