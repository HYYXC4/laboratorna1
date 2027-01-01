from dataclasses import dataclass, field
from datetime import date


@dataclass
class PartRecord:
    id: int
    sku: str
    name: str
    price: float
    quantity: int
    min_stock: int
    max_stock: int
    updated_by: str  # внутрішнє поле, назовні не віддається


@dataclass
class SupplierRecord:
    id: int
    name: str
    phone: str


@dataclass
class DeliveryRecord:
    id: int
    part_id: int
    supplier_id: int
    quantity: int
    unit_price: float
    ordered_on: date
    delivered_on: date


@dataclass
class UserRecord:
    login: str
    role: str


def _default_users() -> dict[str, UserRecord]:
    # заглушка до п'ятої роботи
    return {
        "admin": UserRecord("admin", "admin"),
        "valera": UserRecord("valera", "storekeeper"),
    }


@dataclass
class Store:
    parts: dict[int, PartRecord] = field(default_factory=dict)
    suppliers: dict[int, SupplierRecord] = field(default_factory=dict)
    deliveries: dict[int, DeliveryRecord] = field(default_factory=dict)
    users: dict[str, UserRecord] = field(default_factory=_default_users)
    last_id: int = 0

    def next_id(self) -> int:
        self.last_id += 1
        return self.last_id

    def clear(self) -> None:
        self.parts.clear()
        self.suppliers.clear()
        self.deliveries.clear()
