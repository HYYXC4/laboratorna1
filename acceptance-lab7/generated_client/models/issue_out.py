from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast
import datetime

if TYPE_CHECKING:
  from ..models.part_brief import PartBrief
  from ..models.workshop_brief import WorkshopBrief





T = TypeVar("T", bound="IssueOut")



@_attrs_define
class IssueOut:
    """ 
        Attributes:
            id (int):
            issued_at (datetime.datetime):
            notes (None | str):
            owner_id (int | None):
            part (PartBrief): Стисла деталь у вкладеному вигляді видачі.
            quantity (int):
            returned_at (datetime.datetime | None):
            workshop (WorkshopBrief):
     """

    id: int
    issued_at: datetime.datetime
    notes: None | str
    owner_id: int | None
    part: PartBrief
    quantity: int
    returned_at: datetime.datetime | None
    workshop: WorkshopBrief
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.part_brief import PartBrief # noqa: PLC0415
        from ..models.workshop_brief import WorkshopBrief # noqa: PLC0415
        id = self.id

        issued_at = self.issued_at.isoformat()

        notes: None | str
        notes = self.notes

        owner_id: int | None
        owner_id = self.owner_id

        part = self.part.to_dict()

        quantity = self.quantity

        returned_at: None | str
        if isinstance(self.returned_at, datetime.datetime):
            returned_at = self.returned_at.isoformat()
        else:
            returned_at = self.returned_at

        workshop = self.workshop.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "id": id,
            "issued_at": issued_at,
            "notes": notes,
            "owner_id": owner_id,
            "part": part,
            "quantity": quantity,
            "returned_at": returned_at,
            "workshop": workshop,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.part_brief import PartBrief # noqa: PLC0415
        from ..models.workshop_brief import WorkshopBrief # noqa: PLC0415
        d = dict(src_dict)
        id = d.pop("id")

        issued_at = datetime.datetime.fromisoformat(d.pop("issued_at"))




        def _parse_notes(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        notes = _parse_notes(d.pop("notes"))


        def _parse_owner_id(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        owner_id = _parse_owner_id(d.pop("owner_id"))


        part = PartBrief.from_dict(d.pop("part"))




        quantity = d.pop("quantity")

        def _parse_returned_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                returned_at_type_0 = datetime.datetime.fromisoformat(data)



                return returned_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        returned_at = _parse_returned_at(d.pop("returned_at"))


        workshop = WorkshopBrief.from_dict(d.pop("workshop"))




        issue_out = cls(
            id=id,
            issued_at=issued_at,
            notes=notes,
            owner_id=owner_id,
            part=part,
            quantity=quantity,
            returned_at=returned_at,
            workshop=workshop,
        )


        issue_out.additional_properties = d
        return issue_out

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
