from typing import Any, Protocol

from app.repos.store import PartRecord, Store
from app.schemas.part import PartQuery

SORTS = {"name": lambda p: p.name.lower(), "price": lambda p: p.price, "quantity": lambda p: p.quantity}


class PartRepository(Protocol):
    def find(self, params: PartQuery) -> tuple[list[PartRecord], int]: ...
    def get(self, part_id: int) -> PartRecord | None: ...
    def get_by_sku(self, sku: str) -> PartRecord | None: ...
    def add(self, values: dict[str, Any]) -> PartRecord: ...
    def update(self, part_id: int, values: dict[str, Any]) -> PartRecord: ...
    def delete(self, part_id: int) -> None: ...


class InMemoryPartRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def find(self, params: PartQuery) -> tuple[list[PartRecord], int]:
        # спершу за id: це стабільний порядок для рівних значень
        items = sorted(self.store.parts.values(), key=lambda p: p.id)
        if params.q:
            needle = params.q.lower()
            items = [p for p in items if needle in p.name.lower() or needle in p.sku.lower()]
        if params.min_price is not None:
            items = [p for p in items if p.price >= params.min_price]
        if params.max_price is not None:
            items = [p for p in items if p.price <= params.max_price]
        if params.in_stock is not None:
            items = [p for p in items if (p.quantity > 0) == params.in_stock]
        items.sort(key=SORTS[params.sort.lstrip("-")], reverse=params.sort.startswith("-"))
        return items[params.offset : params.offset + params.limit], len(items)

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
        self.store.parts.pop(part_id, None)
