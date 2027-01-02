from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..models.part_create_condition import PartCreateCondition
from ..models.part_create_unit import PartCreateUnit
from ..types import UNSET, Unset
from typing import cast

if TYPE_CHECKING:
  from ..models.part_create_attributes import PartCreateAttributes





T = TypeVar("T", bound="PartCreate")



@_attrs_define
class PartCreate:
    """ 
        Example:
            {'attributes': {'OEM': '5Q0698151'}, 'category': 'Гальмівна система', 'condition': 'new', 'manufacturer':
                'Brembo', 'minimum_stock': 4, 'name': 'Колодки гальмівні передні', 'quantity_available': 24, 'sku': 'BRK-1042',
                'unit': 'компл', 'unit_price': '1899.99'}

        Attributes:
            category (str):
            manufacturer (str):
            name (str):
            sku (str):
            attributes (PartCreateAttributes | Unset):
            condition (PartCreateCondition | Unset):  Default: PartCreateCondition.NEW.
            minimum_stock (int | Unset):  Default: 0.
            quantity_available (int | Unset):  Default: 0.
            unit (PartCreateUnit | Unset):  Default: PartCreateUnit.ШТ.
            unit_price (float | None | str | Unset):
     """

    category: str
    manufacturer: str
    name: str
    sku: str
    attributes: PartCreateAttributes | Unset = UNSET
    condition: PartCreateCondition | Unset = PartCreateCondition.NEW
    minimum_stock: int | Unset = 0
    quantity_available: int | Unset = 0
    unit: PartCreateUnit | Unset = PartCreateUnit.ШТ
    unit_price: float | None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.part_create_attributes import PartCreateAttributes # noqa: PLC0415
        category = self.category

        manufacturer = self.manufacturer

        name = self.name

        sku = self.sku

        attributes: dict[str, Any] | Unset = UNSET
        if not isinstance(self.attributes, Unset):
            attributes = self.attributes.to_dict()

        condition: str | Unset = UNSET
        if not isinstance(self.condition, Unset):
            condition = self.condition.value


        minimum_stock = self.minimum_stock

        quantity_available = self.quantity_available

        unit: str | Unset = UNSET
        if not isinstance(self.unit, Unset):
            unit = self.unit.value


        unit_price: float | None | str | Unset
        if isinstance(self.unit_price, Unset):
            unit_price = UNSET
        else:
            unit_price = self.unit_price


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "category": category,
            "manufacturer": manufacturer,
            "name": name,
            "sku": sku,
        })
        if attributes is not UNSET:
            field_dict["attributes"] = attributes
        if condition is not UNSET:
            field_dict["condition"] = condition
        if minimum_stock is not UNSET:
            field_dict["minimum_stock"] = minimum_stock
        if quantity_available is not UNSET:
            field_dict["quantity_available"] = quantity_available
        if unit is not UNSET:
            field_dict["unit"] = unit
        if unit_price is not UNSET:
            field_dict["unit_price"] = unit_price

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.part_create_attributes import PartCreateAttributes # noqa: PLC0415
        d = dict(src_dict)
        category = d.pop("category")

        manufacturer = d.pop("manufacturer")

        name = d.pop("name")

        sku = d.pop("sku")

        _attributes = d.pop("attributes", UNSET)
        attributes: PartCreateAttributes | Unset
        if isinstance(_attributes,  Unset):
            attributes = UNSET
        else:
            attributes = PartCreateAttributes.from_dict(_attributes)




        _condition = d.pop("condition", UNSET)
        condition: PartCreateCondition | Unset
        if isinstance(_condition,  Unset):
            condition = UNSET
        else:
            condition = PartCreateCondition(_condition)




        minimum_stock = d.pop("minimum_stock", UNSET)

        quantity_available = d.pop("quantity_available", UNSET)

        _unit = d.pop("unit", UNSET)
        unit: PartCreateUnit | Unset
        if isinstance(_unit,  Unset):
            unit = UNSET
        else:
            unit = PartCreateUnit(_unit)




        def _parse_unit_price(data: object) -> float | None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | str | Unset, data)

        unit_price = _parse_unit_price(d.pop("unit_price", UNSET))


        part_create = cls(
            category=category,
            manufacturer=manufacturer,
            name=name,
            sku=sku,
            attributes=attributes,
            condition=condition,
            minimum_stock=minimum_stock,
            quantity_available=quantity_available,
            unit=unit,
            unit_price=unit_price,
        )


        part_create.additional_properties = d
        return part_create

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
