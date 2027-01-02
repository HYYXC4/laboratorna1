"""DTO API (Pydantic). Жоден фільтр не звертається до ключів JSONB."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ACCOUNT_ROLES, PART_CONDITIONS, PART_UNITS

Condition = Literal["new", "used", "refurbished"]
AccountRole = Literal["user", "employee", "admin"]
PartUnit = Literal["шт", "кг", "л", "м", "компл"]


class PartCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"sku": "BRK-1042", "name": "Колодки гальмівні передні", "category": "Гальмівна система", "manufacturer": "Brembo", "condition": "new", "quantity_available": 24, "unit": "компл", "minimum_stock": 4, "unit_price": "1899.99", "attributes": {"OEM": "5Q0698151"}}})

    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    manufacturer: str = Field(min_length=1, max_length=150)
    condition: Condition = "new"
    quantity_available: int = Field(default=0, ge=0)
    unit: PartUnit = "шт"
    minimum_stock: int = Field(default=0, ge=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    attributes: dict[str, Any] = Field(default_factory=dict)


class PartUpdate(BaseModel):
    """Часткове оновлення номенклатури (лише адміністратор, PATCH /admin/parts)."""

    model_config = ConfigDict(json_schema_extra={"example": {"condition": "used", "quantity_available": 10, "unit_price": "1200.00", "attributes": {"OEM": "5Q0698151"}}})

    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    manufacturer: str | None = Field(default=None, min_length=1, max_length=150)
    condition: Condition | None = None
    quantity_available: int | None = Field(default=None, ge=0)
    unit: PartUnit | None = None
    minimum_stock: int | None = Field(default=None, ge=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    attributes: dict[str, Any] | None = None


class PartOut(BaseModel):
    """v1 деталі. Поле `unit` (лабораторна 6) — сумісне розширення:
    старі клієнти його ігнорують, усі давні поля лишаються на місці."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category: str
    manufacturer: str
    condition: str
    quantity_available: int
    unit: str
    minimum_stock: int
    unit_price: Decimal | None
    attributes: dict[str, Any]
    created_at: datetime


class PartV2Out(BaseModel):
    """v2 деталі (лабораторна 6): несумісна зміна схеми.

    Замість v1-поля `quantity_available: int` кількість і одиниця
    віддаються **окремими полями** `quantity` та `unit`.
    """

    id: int
    sku: str
    name: str
    category: str
    manufacturer: str
    condition: str
    quantity: int
    unit: str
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
    unit: str


class WorkshopCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"code": "ENG-01", "name": "Двигунна дільниця", "responsible_person": "Петренко І. П.", "is_active": True}})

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
    model_config = ConfigDict(json_schema_extra={"example": {"part_id": 1, "workshop_id": 1, "quantity": 2}})

    part_id: int
    workshop_id: int
    quantity: int = Field(gt=0)
    issued_at: datetime | None = None
    # Лише персонал (комірник/адміністратор) може вказати власника-замовника;
    # для звичайного користувача власник завжди форситься в його самого.
    owner_id: int | None = None


class IssueUpdate(BaseModel):
    """Зміна видачі власником/персоналом (поки що — примітка до заявки)."""

    model_config = ConfigDict(json_schema_extra={"example": {"notes": "Потрібно до п'ятниці, наряд 118"}})

    notes: str | None = Field(default=None, max_length=1000)


class IssueReturn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"returned_at": "2027-01-05T09:30:00Z"}})

    returned_at: datetime | None = None


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quantity: int
    issued_at: datetime
    returned_at: datetime | None
    owner_id: int | None
    notes: str | None
    part: PartBrief
    workshop: WorkshopBrief


class SummaryOut(BaseModel):
    parts_count: int
    workshops_count: int
    issues_count: int
    open_issues_count: int
    total_units_available: int


# --- Лабораторна 5: акаунти та токени ----------------------------------------


def _normalize_email(value: Any) -> Any:
    return value.strip().lower() if isinstance(value, str) else value


class RegisterRequest(BaseModel):
    """Публічна реєстрація: роль завжди `user` (замовник)."""

    model_config = ConfigDict(json_schema_extra={"example": {"email": "new.customer@example.com", "password": "password123", "full_name": "Новий Замовник"}})

    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: Any) -> Any:
        return _normalize_email(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"email": "storekeeper@example.com", "password": "store12345"}})

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: Any) -> Any:
        return _normalize_email(value)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.приклад-refresh-токена"}})

    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.приклад-refresh-токена"}})

    refresh_token: str | None = None


class TokenPairOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str | None
    role: str
    is_active: bool
    created_at: datetime


class AccountCreateRequest(RegisterRequest):
    """Створення акаунта адміністратором (з будь-якою роллю)."""

    model_config = ConfigDict(json_schema_extra={"example": {"email": "mechanic@example.com", "password": "password123", "full_name": "Механік Дільниці", "role": "employee"}})

    role: AccountRole = "user"


class AccountUpdateRequest(BaseModel):
    """Адміністративне редагування акаунта: роль, активність, ім'я."""

    model_config = ConfigDict(json_schema_extra={"example": {"role": "employee", "is_active": True}})

    role: AccountRole | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)


# Перевірки, що Literal і CHECK у БД не розійдуться при майбутніх правках.
assert set(PART_CONDITIONS) == set(Condition.__args__)  # type: ignore[attr-defined]
assert set(ACCOUNT_ROLES) == set(AccountRole.__args__)  # type: ignore[attr-defined]
assert set(PART_UNITS) == set(PartUnit.__args__)  # type: ignore[attr-defined]
