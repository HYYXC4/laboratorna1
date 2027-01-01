# Звіт. Лабораторна робота 2. Маршрути, схеми Pydantic і механізм залежностей

Виконав: ____
Варіант 1. Предметна область: склад автозапчастин.

- Гілка: https://github.com/HYYXC4/laboratorna1/tree/lab-02
- Запит на злиття: ____

## Сутності та маршрути
Сутності: деталь (Part), постачальник (Supplier), постачання (Delivery).

- GET /api/v1/parts, 200, вхід: q, limit, offset; вихід: list[PartPublic]
- GET /api/v1/parts/{part_id}, 200, вихід: PartPublic
- POST /api/v1/parts, 201, вхід: PartCreate; вихід: PartPublic
- PATCH /api/v1/parts/{part_id}, 200, вхід: PartUpdate; вихід: PartPublic
- DELETE /api/v1/parts/{part_id}, 204, тільки admin, без тіла
- GET /api/v1/suppliers, 200, вихід: list[SupplierPublic]
- POST /api/v1/suppliers, 201, вхід: SupplierCreate; вихід: SupplierPublic
- GET /api/v1/deliveries, 200, вихід: list[DeliveryPublic]
- POST /api/v1/deliveries, 201, вхід: DeliveryCreate; вихід: DeliveryPublic
- GET /health, 200, вихід: Health

## Схеми головної сутності
```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# артикул: 3-20 латинських літер, цифр або дефісів; відсікає пробіли та кирилицю
Sku = Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{3,20}$", examples=["BRK-1042"])]
# назва: коротше 2 символів не буває, 100 вистачає для рядка накладної
PartName = Annotated[str, Field(min_length=2, max_length=100, examples=["Гальмівні колодки"])]
# ціна в гривнях: не нуль і не більше мільйона, відсікає помилки з зайвими нулями
Price = Annotated[float, Field(ge=0.01, le=1_000_000, examples=[850.0])]
# залишки в штуках: від'ємних не буває, 100 000 перевищує місткість складу
Stock = Annotated[int, Field(ge=0, le=100_000)]


class PartBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    sku: Sku
    name: PartName
    price: Price
    min_stock: Stock = 0
    max_stock: Stock = 1000

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def check_stock_range(self) -> "PartBase":
        if self.min_stock > self.max_stock:
            raise ValueError("min_stock не може бути більшим за max_stock")
        return self


class PartCreate(PartBase):
    model_config = ConfigDict(extra="forbid")

    quantity: Stock = 0


class PartUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sku: Sku | None = None
    name: PartName | None = None
    price: Price | None = None
    min_stock: Stock | None = None
    max_stock: Stock | None = None

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @model_validator(mode="after")
    def check_fields(self) -> "PartUpdate":
        # поле можна не передавати, але не можна стерти значенням null
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("передане поле не може бути null")
        if self.min_stock is not None and self.max_stock is not None:
            if self.min_stock > self.max_stock:
                raise ValueError("min_stock не може бути більшим за max_stock")
        return self


class PartPublic(PartBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quantity: Stock
```

## Спільні залежності (app/api/deps.py)
```python
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, Request

from app.core.config import Settings
from app.repos.delivery import InMemoryDeliveryRepository
from app.repos.part import InMemoryPartRepository
from app.repos.store import Store, UserRecord
from app.repos.supplier import InMemorySupplierRepository
from app.services.delivery import DeliveryService
from app.services.part import PartService
from app.services.supplier import SupplierService

logger = logging.getLogger("uvicorn.error")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_store(request: Request) -> AsyncIterator[Store]:
    # у четвертій роботі тут з'явиться сесія SQLAlchemy
    try:
        yield request.app.state.store
    finally:
        logger.debug("доступ до сховища завершено")


StoreDep = Annotated[Store, Depends(get_store)]


async def current_user(
    store: StoreDep, x_user: Annotated[str | None, Header()] = None
) -> UserRecord:
    user = store.users.get(x_user or "")
    if user is None:
        raise HTTPException(401, "потрібен заголовок X-User з відомим користувачем")
    return user


CurrentUser = Annotated[UserRecord, Depends(current_user)]


async def require_admin(user: CurrentUser) -> None:
    if user.role != "admin":
        raise HTTPException(403, "потрібні права адміністратора")


@dataclass
class Pagination:
    limit: int
    offset: int


async def pagination(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> Pagination:
    return Pagination(limit, offset)


Page = Annotated[Pagination, Depends(pagination)]


async def part_service(store: StoreDep) -> PartService:
    return PartService(InMemoryPartRepository(store), InMemoryDeliveryRepository(store))


async def supplier_service(store: StoreDep) -> SupplierService:
    return SupplierService(InMemorySupplierRepository(store))


async def delivery_service(store: StoreDep) -> DeliveryService:
    return DeliveryService(
        InMemoryDeliveryRepository(store),
        InMemoryPartRepository(store),
        InMemorySupplierRepository(store),
    )


Parts = Annotated[PartService, Depends(part_service)]
Suppliers = Annotated[SupplierService, Depends(supplier_service)]
Deliveries = Annotated[DeliveryService, Depends(delivery_service)]
AppSettings = Annotated[Settings, Depends(get_settings)]
```

## Обробник до і після введення залежностей
До (4 обов'язки: перевірка заголовка, доступ до сховища, перевірка артикула, відповідь):
```python
async def create_part(data: PartCreate, x_user: str | None = Header(None)) -> PartPublic:
    if x_user not in STORE.users:
        raise HTTPException(401)
    if any(p.sku == data.sku for p in STORE.parts.values()):
        raise HTTPException(409)
    ...
```
Після (2 обов'язки: виклик сервісу та формування HTTP-відповіді):
```python
async def create_part(data: PartCreate, service: Parts, user: CurrentUser, ...) -> PartPublic:
    part = service.create(data, user.login)
```

## Протоколи перевірки
### Створення
```
> POST /api/v1/parts
> {"sku":"BRK-1042","name":"Гальмівні колодки","price":850,"quantity":4}

HTTP 201 Created
Location: /api/v1/parts/1
{
  "sku": "BRK-1042",
  "name": "Гальмівні колодки",
  "price": 850.0,
  "min_stock": 0,
  "max_stock": 1000,
  "id": 1,
  "quantity": 4
}
```
### Порушення меж
```
> POST /api/v1/parts
> {"sku":"!","name":"","price":-1,"color":"red"}

HTTP 422 Unprocessable Entity
{
  "detail": [
    {
      "type": "string_pattern_mismatch",
      "loc": [
        "body",
        "sku"
      ],
      "msg": "String should match pattern '^[A-Za-z0-9-]{3,20}$'",
      "input": "!",
      "ctx": {
        "pattern": "^[A-Za-z0-9-]{3,20}$"
      }
    },
    {
      "type": "string_too_short",
      "loc": [
        "body",
        "name"
      ],
      "msg": "String should have at least 2 characters",
      "input": "",
      "ctx": {
        "min_length": 2
      }
    },
    {
      "type": "greater_than_equal",
      "loc": [
        "body",
        "price"
      ],
      "msg": "Input should be greater than or equal to 0.01",
      "input": -1,
      "ctx": {
        "ge": 0.01
      }
    },
    {
      "type": "extra_forbidden",
      "loc": [
        "body",
        "color"
      ],
      "msg": "Extra inputs are not permitted",
      "input": "red"
    }
  ]
}
```
### Часткове оновлення
```
> PATCH /api/v1/parts/1
> {"price":900}

HTTP 200 OK
{
  "sku": "BRK-1042",
  "name": "Гальмівні колодки",
  "price": 900.0,
  "min_stock": 0,
  "max_stock": 1000,
  "id": 1,
  "quantity": 4
}
```

## Тести
```
.............                                                            [100%]
13 passed in 0.51s
```
Тест шарів на коректному коді:
```
.                                                                        [100%]
1 passed in 0.10s
```
Після навмисного порушення (імпорт fastapi у сервісі):
```
F                                                                        [100%]
================================== FAILURES ===================================
___________________________ test_forbidden_imports ____________________________

    def test_forbidden_imports() -> None:
        errors = []
        for target, banned in FORBIDDEN.items():
            path = ROOT / target
            for file in [path] if path.is_file() else path.glob("*.py"):
                errors += [
                    f"{file.relative_to(ROOT.parent).as_posix()}: {name}"
                    for name in imports(file)
                    if name.startswith(banned)
                ]
>       assert not errors, "заборонені імпорти: " + ", ".join(errors)
E       AssertionError: заборонені імпорти: app/services/part.py: fastapi
E       assert not ['app/services/part.py: fastapi']

tests\test_layers.py:37: AssertionError
=========================== short test summary info ===========================
FAILED tests/test_layers.py::test_forbidden_imports - AssertionError: заборон...
1 failed in 0.72s
```

## Висновки
Перевірки типів, довжин, меж, зайвих полів і узгодженості дат перейшли з обробників у схеми.
Перевірка користувача, прав і параметрів сторінки перейшла в залежності.
Правила, яким потрібне сховище (унікальний артикул, наявність постачань), залишились у сервісах і дають 409.
Найбільше труднощів: ____
