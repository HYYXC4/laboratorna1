from dataclasses import dataclass, field
from datetime import date, datetime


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
class WorkshopRecord:
    id: int
    name: str
    phone: str


@dataclass
class IssueRecord:
    id: int
    part_id: int
    workshop_id: int
    quantity: int
    due_date: date
    status: str
    issued_at: datetime
    created_by: str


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
    workshops: dict[int, WorkshopRecord] = field(default_factory=dict)
    issues: dict[int, IssueRecord] = field(default_factory=dict)
    # (користувач, Idempotency-Key) -> (id видачі, тіло запиту); ключ унікальний
    idempotency: dict[tuple[str, str], tuple[int, dict]] = field(default_factory=dict)
    last_id: int = 0

    def next_id(self) -> int:
        self.last_id += 1
        return self.last_id

    def clear(self) -> None:
        self.parts.clear()
        self.suppliers.clear()
        self.deliveries.clear()
        self.workshops.clear()
        self.issues.clear()
        self.idempotency.clear()
