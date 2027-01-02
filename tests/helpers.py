from datetime import date, timedelta

from httpx import AsyncClient

USER = {"X-User": "valera"}
ADMIN = {"X-User": "admin"}


async def make_part(client: AsyncClient, sku: str = "BRK-1", quantity: int = 10, price: float = 100) -> int:
    body = {"sku": sku, "name": f"Деталь {sku}", "price": price, "quantity": quantity}
    response = await client.post("/api/v1/parts", json=body, headers=USER)
    assert response.status_code == 201
    return response.json()["id"]


async def issue_body(client: AsyncClient, part_id: int, quantity: int = 2) -> dict:
    response = await client.post(
        "/api/v1/workshops", json={"name": f"СТО {part_id}", "phone": "+380501234567"}, headers=USER
    )
    assert response.status_code == 201
    due = (date.today() + timedelta(days=7)).isoformat()
    return {"part_id": part_id, "workshop_id": response.json()["id"], "quantity": quantity, "due_date": due}
