import pytest
from httpx import AsyncClient

from helpers import ADMIN, USER, issue_body, make_part

pytestmark = pytest.mark.anyio


async def test_delete_is_idempotent(client: AsyncClient) -> None:
    part_id = await make_part(client)
    first = await client.delete(f"/api/v1/parts/{part_id}", headers=ADMIN)
    second = await client.delete(f"/api/v1/parts/{part_id}", headers=ADMIN)
    assert first.status_code == second.status_code == 204
    assert second.content == b""


async def test_repeat_post_keeps_one_row(client: AsyncClient) -> None:
    part_id = await make_part(client)
    body = await issue_body(client, part_id)
    headers = {**USER, "Idempotency-Key": "k-1"}
    first = await client.post("/api/v1/issues", json=body, headers=headers)
    second = await client.post("/api/v1/issues", json=body, headers=headers)
    assert first.json()["id"] == second.json()["id"]
    assert (await client.get("/api/v1/issues")).json()["total"] == 1
    assert (await client.get(f"/api/v1/parts/{part_id}")).json()["quantity"] == 8
