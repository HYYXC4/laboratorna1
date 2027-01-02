from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

WorkshopName = Annotated[str, Field(min_length=2, max_length=100, examples=["СТО Мотор"])]
Phone = Annotated[str, Field(pattern=r"^\+\d{10,14}$", examples=["+380501234567"])]


class WorkshopBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: WorkshopName
    phone: Phone


class WorkshopCreate(WorkshopBase):
    model_config = ConfigDict(extra="forbid")


class WorkshopUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: WorkshopName | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def no_nulls(self) -> "WorkshopUpdate":
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("передане поле не може бути null")
        return self


class WorkshopPublic(WorkshopBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
