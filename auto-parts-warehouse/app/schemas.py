"""DTO API (Pydantic). Жоден фільтр не звертається до ключів JSONB."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import PART_CONDITIONS

Condition = Literal["new", "used", "refurbished"]


class PartCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    manufacturer: str = Field(min_length=1, max_length=150)
    condition: Condition = "new"
    quantity_available: int = Field(default=0, ge=0)
    minimum_stock: int = Field(default=0, ge=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    attributes: dict[str, Any] = Field(default_factory=dict)


class PartOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category: str
    manufacturer: str
    condition: str
    quantity_available: int
    minimum_stock: int
    unit_price: Decimal | None
    attributes: dict[str, Any]
    created_at: datetime


class PartBrief(BaseModel):
    """Стисла деталь у вкладеному вигляді видачі."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category: str
    manufacturer: str
    condition: str


class WorkshopCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=1, max_length=255)
    responsible_person: str | None = None
    is_active: bool = True


class WorkshopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    responsible_person: str | None
    is_active: bool


class WorkshopBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class IssueCreate(BaseModel):
    part_id: int
    workshop_id: int
    quantity: int = Field(gt=0)
    issued_at: datetime | None = None


class IssueReturn(BaseModel):
    returned_at: datetime | None = None


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quantity: int
    issued_at: datetime
    returned_at: datetime | None
    part: PartBrief
    workshop: WorkshopBrief


class SummaryOut(BaseModel):
    parts_count: int
    workshops_count: int
    issues_count: int
    open_issues_count: int
    total_units_available: int


# Перевірка, що Literal і CHECK у БД не розійдуться при майбутніх правках.
assert set(PART_CONDITIONS) == set(Condition.__args__)  # type: ignore[attr-defined]
