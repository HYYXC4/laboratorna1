from app.repos.delivery import DeliveryRepository
from app.repos.part import PartRepository
from app.repos.store import PartRecord
from app.schemas.part import PartCreate, PartUpdate
from app.services.errors import ConflictError


class PartService:
    def __init__(self, parts: PartRepository, deliveries: DeliveryRepository) -> None:
        self.parts = parts
        self.deliveries = deliveries

    def search(self, query: str | None, limit: int, offset: int) -> list[PartRecord]:
        return self.parts.find(query, limit, offset)

    def get(self, part_id: int) -> PartRecord | None:
        return self.parts.get(part_id)

    def create(self, data: PartCreate, login: str) -> PartRecord:
        if self.parts.get_by_sku(data.sku):
            raise ConflictError("деталь з таким артикулом уже є")
        return self.parts.add({**data.model_dump(), "updated_by": login})

    def update(self, part_id: int, data: PartUpdate, login: str) -> PartRecord | None:
        current = self.parts.get(part_id)
        if current is None:
            return None
        # тільки передані поля, інакше решта затреться значенням None
        fields = data.model_dump(exclude_unset=True)
        other = self.parts.get_by_sku(fields["sku"]) if "sku" in fields else None
        if other and other.id != part_id:
            raise ConflictError("деталь з таким артикулом уже є")
        if fields.get("min_stock", current.min_stock) > fields.get("max_stock", current.max_stock):
            raise ConflictError("min_stock став би більшим за max_stock")
        return self.parts.update(part_id, {**fields, "updated_by": login})

    def delete(self, part_id: int) -> bool:
        if self.parts.get(part_id) is None:
            return False
        if self.deliveries.has_part(part_id):
            raise ConflictError("деталь має постачання, видалити не можна")
        self.parts.delete(part_id)
        return True
