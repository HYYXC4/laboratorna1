from app.repos.store import SupplierRecord
from app.repos.supplier import SupplierRepository
from app.schemas.supplier import SupplierCreate


class SupplierService:
    def __init__(self, suppliers: SupplierRepository) -> None:
        self.suppliers = suppliers

    def search(self, limit: int, offset: int) -> tuple[list[SupplierRecord], int]:
        return self.suppliers.all(limit, offset), self.suppliers.count()

    def get(self, supplier_id: int) -> SupplierRecord | None:
        return self.suppliers.get(supplier_id)

    def create(self, data: SupplierCreate) -> SupplierRecord:
        return self.suppliers.add(data.model_dump())
