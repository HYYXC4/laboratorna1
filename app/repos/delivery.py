from typing import Any, Protocol

from app.repos.store import DeliveryRecord, Store


class DeliveryRepository(Protocol):
    def all(self, limit: int, offset: int) -> list[DeliveryRecord]: ...
    def count(self) -> int: ...
    def get(self, delivery_id: int) -> DeliveryRecord | None: ...
    def has_part(self, part_id: int) -> bool: ...
    def add(self, values: dict[str, Any]) -> DeliveryRecord: ...


class InMemoryDeliveryRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def count(self) -> int:
        return len(self.store.deliveries)

    def get(self, delivery_id: int) -> DeliveryRecord | None:
        return self.store.deliveries.get(delivery_id)

    def all(self, limit: int, offset: int) -> list[DeliveryRecord]:
        return list(self.store.deliveries.values())[offset : offset + limit]

    def has_part(self, part_id: int) -> bool:
        return any(d.part_id == part_id for d in self.store.deliveries.values())

    def add(self, values: dict[str, Any]) -> DeliveryRecord:
        record = DeliveryRecord(id=self.store.next_id(), **values)
        self.store.deliveries[record.id] = record
        return record
