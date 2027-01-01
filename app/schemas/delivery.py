from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DeliveryBase(BaseModel):
    # ідентифікатори починаються з 1
    part_id: int = Field(ge=1, le=1_000_000_000)
    supplier_id: int = Field(ge=1, le=1_000_000_000)
    # в одному постачанні від 1 до 10 000 штук
    quantity: int = Field(ge=1, le=10_000)
    # закупівельна ціна в гривнях
    unit_price: float = Field(ge=0.01, le=1_000_000)
    ordered_on: date = Field(examples=["2026-12-20"])
    delivered_on: date = Field(examples=["2026-12-24"])

    @field_validator("ordered_on")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("дата замовлення не може бути в майбутньому")
        return value

    @model_validator(mode="after")
    def check_dates(self) -> "DeliveryBase":
        if self.delivered_on < self.ordered_on:
            raise ValueError("дата постачання раніша за дату замовлення")
        return self


class DeliveryCreate(DeliveryBase):
    model_config = ConfigDict(extra="forbid")


class DeliveryPublic(DeliveryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
