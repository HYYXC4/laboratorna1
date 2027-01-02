from datetime import datetime

from app.repos.issue import InMemoryIssueRepository
from app.repos.part import PartRepository
from app.repos.store import IssueRecord, PartRecord
from app.repos.workshop import InMemoryWorkshopRepository
from app.schemas.issue import IssueCreate, IssueQuery, IssueUpdate
from app.services.errors import ConflictError, ForbiddenError, NotFoundError


class IssueService:
    def __init__(
        self,
        issues: InMemoryIssueRepository,
        parts: PartRepository,
        workshops: InMemoryWorkshopRepository,
    ) -> None:
        self.issues = issues
        self.parts = parts
        self.workshops = workshops

    def search(self, params: IssueQuery) -> tuple[list[IssueRecord], int]:
        return self.issues.find(params)

    def get(self, issue_id: int) -> IssueRecord | None:
        return self.issues.get(issue_id)

    def part(self, part_id: int) -> PartRecord | None:
        return self.parts.get(part_id)

    def create(self, data: IssueCreate, login: str, key: str | None) -> IssueRecord:
        # між перевіркою ключа й записом немає await, тому в одному воркері це атомарно
        body = data.model_dump(mode="json")
        if key:
            saved = self.issues.recall(login, key)
            if saved:
                if saved[1] != body:
                    raise ConflictError("цей Idempotency-Key вже використано з іншим тілом")
                return self.issues.get(saved[0])
        part = self.parts.get(data.part_id)
        if part is None:
            raise NotFoundError("деталь не знайдена")
        if self.workshops.get(data.workshop_id) is None:
            raise NotFoundError("майстерня не знайдена")
        if part.quantity < data.quantity:
            raise ConflictError("недостатньо деталей на складі")
        record = self.issues.add(
            {**data.model_dump(), "status": "open", "issued_at": datetime.now(), "created_by": login}
        )
        self.parts.update(part.id, {"quantity": part.quantity - data.quantity})
        if key:
            self.issues.remember(login, key, record.id, body)
        return record

    def close(self, issue_id: int, data: IssueUpdate, login: str, role: str) -> IssueRecord | None:
        record = self.issues.get(issue_id)
        if record is None:
            return None
        if record.created_by != login and role != "admin":
            raise ForbiddenError("чужу видачу закриває лише автор або admin")
        if record.status != "open":
            raise ConflictError("видача вже закрита")
        if data.status == "returned":
            part = self.parts.get(record.part_id)
            self.parts.update(part.id, {"quantity": part.quantity + record.quantity})
        record.status = data.status
        return record
