from typing import Annotated, Literal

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


class PartReplace(PartBase):
    # PUT: ресурс замінюється цілком, залишок змінюють лише постачання та видачі
    model_config = ConfigDict(extra="forbid")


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


class PartQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(None, max_length=100)
    min_price: float | None = Field(None, ge=0, le=1_000_000)
    max_price: float | None = Field(None, ge=0, le=1_000_000)
    in_stock: bool | None = None
    # білий список сортувань
    sort: Literal["name", "-name", "price", "-price", "quantity", "-quantity"] = "name"
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=100_000)
