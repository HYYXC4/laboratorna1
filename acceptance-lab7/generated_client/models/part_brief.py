from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset







T = TypeVar("T", bound="PartBrief")



@_attrs_define
class PartBrief:
    """ Стисла деталь у вкладеному вигляді видачі.

        Attributes:
            category (str):
            condition (str):
            id (int):
            manufacturer (str):
            name (str):
            sku (str):
            unit (str):
     """

    category: str
    condition: str
    id: int
    manufacturer: str
    name: str
    sku: str
    unit: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        category = self.category

        condition = self.condition

        id = self.id

        manufacturer = self.manufacturer

        name = self.name

        sku = self.sku

        unit = self.unit


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "category": category,
            "condition": condition,
            "id": id,
            "manufacturer": manufacturer,
            "name": name,
            "sku": sku,
            "unit": unit,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        category = d.pop("category")

        condition = d.pop("condition")

        id = d.pop("id")

        manufacturer = d.pop("manufacturer")

        name = d.pop("name")

        sku = d.pop("sku")

        unit = d.pop("unit")

        part_brief = cls(
            category=category,
            condition=condition,
            id=id,
            manufacturer=manufacturer,
            name=name,
            sku=sku,
            unit=unit,
        )


        part_brief.additional_properties = d
        return part_brief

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
