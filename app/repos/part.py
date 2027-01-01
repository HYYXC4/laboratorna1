from typing import Any, Protocol

from app.repos.store import PartRecord, Store


class PartRepository(Protocol):
    def find(self, query: str | None, limit: int, offset: int) -> list[PartRecord]: ...
    def get(self, part_id: int) -> PartRecord | None: ...
    def get_by_sku(self, sku: str) -> PartRecord | None: ...
    def add(self, values: dict[str, Any]) -> PartRecord: ...
    def update(self, part_id: int, values: dict[str, Any]) -> PartRecord: ...
    def delete(self, part_id: int) -> None: ...


class InMemoryPartRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def find(self, query: str | None, limit: int, offset: int) -> list[PartRecord]:
        items = list(self.store.parts.values())
        if query:
            needle = query.lower()
            items = [p for p in items if needle in p.name.lower() or needle in p.sku.lower()]
        return items[offset : offset + limit]

    def get(self, part_id: int) -> PartRecord | None:
        return self.store.parts.get(part_id)

    def get_by_sku(self, sku: str) -> PartRecord | None:
        return next((p for p in self.store.parts.values() if p.sku == sku), None)

    def add(self, values: dict[str, Any]) -> PartRecord:
        record = PartRecord(id=self.store.next_id(), **values)
        self.store.parts[record.id] = record
        return record

    def update(self, part_id: int, values: dict[str, Any]) -> PartRecord:
        record = self.store.parts[part_id]
        for name, value in values.items():
            setattr(record, name, value)
        return record

    def delete(self, part_id: int) -> None:
        del self.store.parts[part_id]
