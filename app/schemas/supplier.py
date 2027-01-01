from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# назва постачальника: від 2 до 100 символів
SupplierName = Annotated[str, Field(min_length=2, max_length=100, examples=["АвтоОпт"])]
# телефон у міжнародному форматі: плюс і 10-14 цифр
Phone = Annotated[str, Field(pattern=r"^\+\d{10,14}$", examples=["+380501234567"])]


class SupplierBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: SupplierName
    phone: Phone


class SupplierCreate(SupplierBase):
    model_config = ConfigDict(extra="forbid")


class SupplierPublic(SupplierBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
