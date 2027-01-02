from typing import Any, Protocol

from app.repos.store import Store, SupplierRecord


class SupplierRepository(Protocol):
    def all(self, limit: int, offset: int) -> list[SupplierRecord]: ...
    def count(self) -> int: ...
    def get(self, supplier_id: int) -> SupplierRecord | None: ...
    def add(self, values: dict[str, Any]) -> SupplierRecord: ...


class InMemorySupplierRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def count(self) -> int:
        return len(self.store.suppliers)

    def all(self, limit: int, offset: int) -> list[SupplierRecord]:
        return list(self.store.suppliers.values())[offset : offset + limit]

    def get(self, supplier_id: int) -> SupplierRecord | None:
        return self.store.suppliers.get(supplier_id)

    def add(self, values: dict[str, Any]) -> SupplierRecord:
        record = SupplierRecord(id=self.store.next_id(), **values)
        self.store.suppliers[record.id] = record
        return record
