from typing import Any

from app.repos.store import IssueRecord, Store
from app.schemas.issue import IssueQuery


class InMemoryIssueRepository:
    def __init__(self, store: Store) -> None:
        self.store = store

    def find(self, params: IssueQuery) -> tuple[list[IssueRecord], int]:
        items = sorted(self.store.issues.values(), key=lambda i: i.id)
        if params.part_id is not None:
            items = [i for i in items if i.part_id == params.part_id]
        if params.workshop_id is not None:
            items = [i for i in items if i.workshop_id == params.workshop_id]
        if params.status is not None:
            items = [i for i in items if i.status == params.status]
        return items[params.offset : params.offset + params.limit], len(items)

    def get(self, issue_id: int) -> IssueRecord | None:
        return self.store.issues.get(issue_id)

    def has_part(self, part_id: int) -> bool:
        return any(i.part_id == part_id for i in self.store.issues.values())

    def has_workshop(self, workshop_id: int) -> bool:
        return any(i.workshop_id == workshop_id for i in self.store.issues.values())

    def add(self, values: dict[str, Any]) -> IssueRecord:
        record = IssueRecord(id=self.store.next_id(), **values)
        self.store.issues[record.id] = record
        return record

    def recall(self, login: str, key: str) -> tuple[int, dict] | None:
        return self.store.idempotency.get((login, key))

    def remember(self, login: str, key: str, issue_id: int, body: dict) -> None:
        self.store.idempotency[(login, key)] = (issue_id, body)
