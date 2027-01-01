from app.repos.store import SupplierRecord
from app.repos.supplier import SupplierRepository
from app.schemas.supplier import SupplierCreate


class SupplierService:
    def __init__(self, suppliers: SupplierRepository) -> None:
        self.suppliers = suppliers

    def list(self, limit: int, offset: int) -> list[SupplierRecord]:
        return self.suppliers.all(limit, offset)

    def create(self, data: SupplierCreate) -> SupplierRecord:
        return self.suppliers.add(data.model_dump())
