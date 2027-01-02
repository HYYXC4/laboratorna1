from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset







T = TypeVar("T", bound="SummaryOut")



@_attrs_define
class SummaryOut:
    """ 
        Attributes:
            issues_count (int):
            open_issues_count (int):
            parts_count (int):
            total_units_available (int):
            workshops_count (int):
     """

    issues_count: int
    open_issues_count: int
    parts_count: int
    total_units_available: int
    workshops_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        issues_count = self.issues_count

        open_issues_count = self.open_issues_count

        parts_count = self.parts_count

        total_units_available = self.total_units_available

        workshops_count = self.workshops_count


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "issues_count": issues_count,
            "open_issues_count": open_issues_count,
            "parts_count": parts_count,
            "total_units_available": total_units_available,
            "workshops_count": workshops_count,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        issues_count = d.pop("issues_count")

        open_issues_count = d.pop("open_issues_count")

        parts_count = d.pop("parts_count")

        total_units_available = d.pop("total_units_available")

        workshops_count = d.pop("workshops_count")

        summary_out = cls(
            issues_count=issues_count,
            open_issues_count=open_issues_count,
            parts_count=parts_count,
            total_units_available=total_units_available,
            workshops_count=workshops_count,
        )


        summary_out.additional_properties = d
        return summary_out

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
