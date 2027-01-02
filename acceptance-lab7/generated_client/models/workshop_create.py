from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..types import UNSET, Unset
from typing import cast






T = TypeVar("T", bound="WorkshopCreate")



@_attrs_define
class WorkshopCreate:
    """ 
        Example:
            {'code': 'ENG-01', 'is_active': True, 'name': 'Двигунна дільниця', 'responsible_person': 'Петренко І. П.'}

        Attributes:
            code (str):
            name (str):
            is_active (bool | Unset):  Default: True.
            responsible_person (None | str | Unset):
     """

    code: str
    name: str
    is_active: bool | Unset = True
    responsible_person: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        code = self.code

        name = self.name

        is_active = self.is_active

        responsible_person: None | str | Unset
        if isinstance(self.responsible_person, Unset):
            responsible_person = UNSET
        else:
            responsible_person = self.responsible_person


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "code": code,
            "name": name,
        })
        if is_active is not UNSET:
            field_dict["is_active"] = is_active
        if responsible_person is not UNSET:
            field_dict["responsible_person"] = responsible_person

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        code = d.pop("code")

        name = d.pop("name")

        is_active = d.pop("is_active", UNSET)

        def _parse_responsible_person(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        responsible_person = _parse_responsible_person(d.pop("responsible_person", UNSET))


        workshop_create = cls(
            code=code,
            name=name,
            is_active=is_active,
            responsible_person=responsible_person,
        )


        workshop_create.additional_properties = d
        return workshop_create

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
