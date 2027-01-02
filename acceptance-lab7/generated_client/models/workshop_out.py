from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast






T = TypeVar("T", bound="WorkshopOut")



@_attrs_define
class WorkshopOut:
    """ 
        Attributes:
            code (str):
            id (int):
            is_active (bool):
            name (str):
            responsible_person (None | str):
     """

    code: str
    id: int
    is_active: bool
    name: str
    responsible_person: None | str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        code = self.code

        id = self.id

        is_active = self.is_active

        name = self.name

        responsible_person: None | str
        responsible_person = self.responsible_person


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "code": code,
            "id": id,
            "is_active": is_active,
            "name": name,
            "responsible_person": responsible_person,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        code = d.pop("code")

        id = d.pop("id")

        is_active = d.pop("is_active")

        name = d.pop("name")

        def _parse_responsible_person(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        responsible_person = _parse_responsible_person(d.pop("responsible_person"))


        workshop_out = cls(
            code=code,
            id=id,
            is_active=is_active,
            name=name,
            responsible_person=responsible_person,
        )


        workshop_out.additional_properties = d
        return workshop_out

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
