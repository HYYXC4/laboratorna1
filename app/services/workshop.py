from app.repos.issue import InMemoryIssueRepository
from app.repos.store import WorkshopRecord
from app.repos.workshop import InMemoryWorkshopRepository
from app.schemas.workshop import WorkshopCreate, WorkshopUpdate
from app.services.errors import ConflictError


class WorkshopService:
    def __init__(
        self, workshops: InMemoryWorkshopRepository, issues: InMemoryIssueRepository
    ) -> None:
        self.workshops = workshops
        self.issues = issues

    def search(self, limit: int, offset: int) -> tuple[list[WorkshopRecord], int]:
        return self.workshops.find(limit, offset)

    def get(self, workshop_id: int) -> WorkshopRecord | None:
        return self.workshops.get(workshop_id)

    def create(self, data: WorkshopCreate) -> WorkshopRecord:
        if self.workshops.get_by_name(data.name):
            raise ConflictError("майстерня з такою назвою вже є")
        return self.workshops.add(data.model_dump())

    def update(self, workshop_id: int, data: WorkshopUpdate) -> WorkshopRecord | None:
        if self.workshops.get(workshop_id) is None:
            return None
        fields = data.model_dump(exclude_unset=True)
        other = self.workshops.get_by_name(fields["name"]) if "name" in fields else None
        if other and other.id != workshop_id:
            raise ConflictError("майстерня з такою назвою вже є")
        return self.workshops.update(workshop_id, fields)

    def delete(self, workshop_id: int) -> None:
        if self.issues.has_workshop(workshop_id):
            raise ConflictError("майстерня має видачі, видалити не можна")
        self.workshops.delete(workshop_id)
