from typing import Any

from app.repos.store import Store, WorkshopRecord


class InMemoryWorkshopRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def find(self, limit: int, offset: int) -> tuple[list[WorkshopRecord], int]:
        items = list(self.store.workshops.values())
        return items[offset : offset + limit], len(items)

    def get(self, workshop_id: int) -> WorkshopRecord | None:
        return self.store.workshops.get(workshop_id)

    def get_by_name(self, name: str) -> WorkshopRecord | None:
        needle = name.lower()
        return next((w for w in self.store.workshops.values() if w.name.lower() == needle), None)

    def add(self, values: dict[str, Any]) -> WorkshopRecord:
        record = WorkshopRecord(id=self.store.next_id(), **values)
        self.store.workshops[record.id] = record
        return record

    def update(self, workshop_id: int, values: dict[str, Any]) -> WorkshopRecord:
        record = self.store.workshops[workshop_id]
        for name, value in values.items():
            setattr(record, name, value)
        return record

    def delete(self, workshop_id: int) -> None:
        self.store.workshops.pop(workshop_id, None)
