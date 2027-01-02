import pytest
from httpx import AsyncClient

from helpers import ADMIN, USER, issue_body, make_part

pytestmark = pytest.mark.anyio

PARTS = "/api/v1/parts"


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=1000000", "offset=-1", "sort=id%3B+drop+table"]
)
async def test_bad_collection_params(client: AsyncClient, query: str) -> None:
    assert (await client.get(f"{PARTS}?{query}")).status_code == 422


async def test_filters_sort_and_envelope(client: AsyncClient) -> None:
    await make_part(client, "AAA-1", quantity=0, price=50)
    await make_part(client, "BBB-2", quantity=5, price=200)
    await make_part(client, "CCC-3", quantity=5, price=200)
    empty = (await client.get(f"{PARTS}?in_stock=false")).json()
    assert [p["sku"] for p in empty["items"]] == ["AAA-1"]
    page = (await client.get(f"{PARTS}?sort=-price&limit=2")).json()
    assert page["total"] == 3
    assert [p["sku"] for p in page["items"]] == ["BBB-2", "CCC-3"]
    assert (await client.get(f"{PARTS}?min_price=1000")).json()["items"] == []


async def test_put_replaces(client: AsyncClient) -> None:
    part_id = await make_part(client)
    body = {"sku": "NEW-1", "name": "Нова назва", "price": 5}
    response = await client.put(f"{PARTS}/{part_id}", json=body, headers=USER)
    assert response.status_code == 200
    assert response.json()["quantity"] == 10
    assert (await client.put(f"{PARTS}/999", json=body, headers=USER)).status_code == 404


async def test_conflicts_and_foreign_issue(client: AsyncClient) -> None:
    part_id = await make_part(client)
    body = await issue_body(client, part_id)
    created = await client.post("/api/v1/issues", json=body, headers=ADMIN)
    assert created.status_code == 201
    url = created.headers["Location"]
    close = {"status": "returned"}
    assert (await client.patch(url, json=close, headers=USER)).status_code == 403
    assert (await client.patch(url, json=close, headers=ADMIN)).status_code == 200
    assert (await client.patch(url, json=close, headers=ADMIN)).status_code == 409
    assert (await client.delete(f"{PARTS}/{part_id}", headers=ADMIN)).status_code == 409
    too_many = {**body, "quantity": 100}
    assert (await client.post("/api/v1/issues", json=too_many, headers=USER)).status_code == 409


async def test_nested_equals_filter_and_expand(client: AsyncClient) -> None:
    part_id = await make_part(client)
    body = await issue_body(client, part_id)
    await client.post("/api/v1/issues", json=body, headers=USER)
    nested = (await client.get(f"{PARTS}/{part_id}/issues")).json()
    filtered = (await client.get(f"/api/v1/issues?part_id={part_id}")).json()
    assert nested["items"] == filtered["items"]
    expanded = (await client.get("/api/v1/issues?expand=part")).json()
    assert expanded["items"][0]["part"]["sku"] == "BRK-1"
    assert (await client.get("/api/v1/issues?expand=secret_field")).status_code == 422
