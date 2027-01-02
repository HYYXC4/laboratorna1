from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast
import datetime

if TYPE_CHECKING:
  from ..models.part_out_attributes import PartOutAttributes





T = TypeVar("T", bound="PartOut")



@_attrs_define
class PartOut:
    """ v1 деталі. Поле `unit` (лабораторна 6) — сумісне розширення:
    старі клієнти його ігнорують, усі давні поля лишаються на місці.

        Attributes:
            attributes (PartOutAttributes):
            category (str):
            condition (str):
            created_at (datetime.datetime):
            id (int):
            manufacturer (str):
            minimum_stock (int):
            name (str):
            quantity_available (int):
            sku (str):
            unit (str):
            unit_price (None | str):
     """

    attributes: PartOutAttributes
    category: str
    condition: str
    created_at: datetime.datetime
    id: int
    manufacturer: str
    minimum_stock: int
    name: str
    quantity_available: int
    sku: str
    unit: str
    unit_price: None | str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.part_out_attributes import PartOutAttributes # noqa: PLC0415
        attributes = self.attributes.to_dict()

        category = self.category

        condition = self.condition

        created_at = self.created_at.isoformat()

        id = self.id

        manufacturer = self.manufacturer

        minimum_stock = self.minimum_stock

        name = self.name

        quantity_available = self.quantity_available

        sku = self.sku

        unit = self.unit

        unit_price: None | str
        unit_price = self.unit_price


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "attributes": attributes,
            "category": category,
            "condition": condition,
            "created_at": created_at,
            "id": id,
            "manufacturer": manufacturer,
            "minimum_stock": minimum_stock,
            "name": name,
            "quantity_available": quantity_available,
            "sku": sku,
            "unit": unit,
            "unit_price": unit_price,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.part_out_attributes import PartOutAttributes # noqa: PLC0415
        d = dict(src_dict)
        attributes = PartOutAttributes.from_dict(d.pop("attributes"))




        category = d.pop("category")

        condition = d.pop("condition")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))




        id = d.pop("id")

        manufacturer = d.pop("manufacturer")

        minimum_stock = d.pop("minimum_stock")

        name = d.pop("name")

        quantity_available = d.pop("quantity_available")

        sku = d.pop("sku")

        unit = d.pop("unit")

        def _parse_unit_price(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        unit_price = _parse_unit_price(d.pop("unit_price"))


        part_out = cls(
            attributes=attributes,
            category=category,
            condition=condition,
            created_at=created_at,
            id=id,
            manufacturer=manufacturer,
            minimum_stock=minimum_stock,
            name=name,
            quantity_available=quantity_available,
            sku=sku,
            unit=unit,
            unit_price=unit_price,
        )


        part_out.additional_properties = d
        return part_out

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
