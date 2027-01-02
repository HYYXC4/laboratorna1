from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.part import PartPublic

Status = Literal["open", "returned", "installed"]


class IssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part_id: int = Field(ge=1)
    workshop_id: int = Field(ge=1)
    quantity: int = Field(ge=1, le=10_000)
    # термін, до якого деталь треба встановити або повернути
    due_date: date = Field(examples=["2027-02-01"])

    @field_validator("due_date")
    @classmethod
    def not_in_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("термін не може бути в минулому")
        return value


class IssueUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # відкриту видачу можна лише закрити
    status: Literal["returned", "installed"]


class IssuePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    part_id: int
    workshop_id: int
    quantity: int
    due_date: date
    status: Status
    issued_at: datetime
    created_by: str
    part: PartPublic | None = None


class IssueQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part_id: int | None = Field(None, ge=1)
    workshop_id: int | None = Field(None, ge=1)
    status: Status | None = None
    expand: Literal["part"] | None = None
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=100_000)
