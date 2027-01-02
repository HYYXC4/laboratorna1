from app.repos.delivery import DeliveryRepository
from app.repos.part import PartRepository
from app.repos.store import DeliveryRecord
from app.repos.supplier import SupplierRepository
from app.schemas.delivery import DeliveryCreate
from app.services.errors import ConflictError, NotFoundError

MAX_STOCK = 100_000


class DeliveryService:
    def __init__(
        self,
        deliveries: DeliveryRepository,
        parts: PartRepository,
        suppliers: SupplierRepository,
    ) -> None:
        self.deliveries = deliveries
        self.parts = parts
        self.suppliers = suppliers

    def search(self, limit: int, offset: int) -> tuple[list[DeliveryRecord], int]:
        return self.deliveries.all(limit, offset), self.deliveries.count()

    def get(self, delivery_id: int) -> DeliveryRecord | None:
        return self.deliveries.get(delivery_id)

    def create(self, data: DeliveryCreate) -> DeliveryRecord:
        part = self.parts.get(data.part_id)
        if part is None:
            raise NotFoundError("деталь не знайдена")
        if self.suppliers.get(data.supplier_id) is None:
            raise NotFoundError("постачальник не знайдений")
        quantity = part.quantity + data.quantity
        if quantity > MAX_STOCK:
            raise ConflictError("залишок перевищив би місткість складу")
        record = self.deliveries.add(data.model_dump())
        self.parts.update(part.id, {"quantity": quantity})
        return record
