from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..models.part_update_condition_type_0 import PartUpdateConditionType0
from ..models.part_update_unit_type_0 import PartUpdateUnitType0
from ..types import UNSET, Unset
from typing import cast

if TYPE_CHECKING:
  from ..models.part_update_attributes_type_0 import PartUpdateAttributesType0





T = TypeVar("T", bound="PartUpdate")



@_attrs_define
class PartUpdate:
    """ Часткове оновлення номенклатури (лише адміністратор, PATCH /admin/parts).

        Example:
            {'attributes': {'OEM': '5Q0698151'}, 'condition': 'used', 'quantity_available': 10, 'unit_price': '1200.00'}

        Attributes:
            attributes (None | PartUpdateAttributesType0 | Unset):
            category (None | str | Unset):
            condition (None | PartUpdateConditionType0 | Unset):
            manufacturer (None | str | Unset):
            minimum_stock (int | None | Unset):
            name (None | str | Unset):
            quantity_available (int | None | Unset):
            unit (None | PartUpdateUnitType0 | Unset):
            unit_price (float | None | str | Unset):
     """

    attributes: None | PartUpdateAttributesType0 | Unset = UNSET
    category: None | str | Unset = UNSET
    condition: None | PartUpdateConditionType0 | Unset = UNSET
    manufacturer: None | str | Unset = UNSET
    minimum_stock: int | None | Unset = UNSET
    name: None | str | Unset = UNSET
    quantity_available: int | None | Unset = UNSET
    unit: None | PartUpdateUnitType0 | Unset = UNSET
    unit_price: float | None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.part_update_attributes_type_0 import PartUpdateAttributesType0 # noqa: PLC0415
        attributes: dict[str, Any] | None | Unset
        if isinstance(self.attributes, Unset):
            attributes = UNSET
        elif isinstance(self.attributes, PartUpdateAttributesType0):
            attributes = self.attributes.to_dict()
        else:
            attributes = self.attributes

        category: None | str | Unset
        if isinstance(self.category, Unset):
            category = UNSET
        else:
            category = self.category

        condition: None | str | Unset
        if isinstance(self.condition, Unset):
            condition = UNSET
        elif isinstance(self.condition, PartUpdateConditionType0):
            condition = self.condition.value
        else:
            condition = self.condition

        manufacturer: None | str | Unset
        if isinstance(self.manufacturer, Unset):
            manufacturer = UNSET
        else:
            manufacturer = self.manufacturer

        minimum_stock: int | None | Unset
        if isinstance(self.minimum_stock, Unset):
            minimum_stock = UNSET
        else:
            minimum_stock = self.minimum_stock

        name: None | str | Unset
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        quantity_available: int | None | Unset
        if isinstance(self.quantity_available, Unset):
            quantity_available = UNSET
        else:
            quantity_available = self.quantity_available

        unit: None | str | Unset
        if isinstance(self.unit, Unset):
            unit = UNSET
        elif isinstance(self.unit, PartUpdateUnitType0):
            unit = self.unit.value
        else:
            unit = self.unit

        unit_price: float | None | str | Unset
        if isinstance(self.unit_price, Unset):
            unit_price = UNSET
        else:
            unit_price = self.unit_price


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
        })
        if attributes is not UNSET:
            field_dict["attributes"] = attributes
        if category is not UNSET:
            field_dict["category"] = category
        if condition is not UNSET:
            field_dict["condition"] = condition
        if manufacturer is not UNSET:
            field_dict["manufacturer"] = manufacturer
        if minimum_stock is not UNSET:
            field_dict["minimum_stock"] = minimum_stock
        if name is not UNSET:
            field_dict["name"] = name
        if quantity_available is not UNSET:
            field_dict["quantity_available"] = quantity_available
        if unit is not UNSET:
            field_dict["unit"] = unit
        if unit_price is not UNSET:
            field_dict["unit_price"] = unit_price

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.part_update_attributes_type_0 import PartUpdateAttributesType0 # noqa: PLC0415
        d = dict(src_dict)
        def _parse_attributes(data: object) -> None | PartUpdateAttributesType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                attributes_type_0 = PartUpdateAttributesType0.from_dict(data)



                return attributes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PartUpdateAttributesType0 | Unset, data)

        attributes = _parse_attributes(d.pop("attributes", UNSET))


        def _parse_category(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        category = _parse_category(d.pop("category", UNSET))


        def _parse_condition(data: object) -> None | PartUpdateConditionType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                condition_type_0 = PartUpdateConditionType0(data)



                return condition_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PartUpdateConditionType0 | Unset, data)

        condition = _parse_condition(d.pop("condition", UNSET))


        def _parse_manufacturer(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        manufacturer = _parse_manufacturer(d.pop("manufacturer", UNSET))


        def _parse_minimum_stock(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        minimum_stock = _parse_minimum_stock(d.pop("minimum_stock", UNSET))


        def _parse_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        name = _parse_name(d.pop("name", UNSET))


        def _parse_quantity_available(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        quantity_available = _parse_quantity_available(d.pop("quantity_available", UNSET))


        def _parse_unit(data: object) -> None | PartUpdateUnitType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                unit_type_0 = PartUpdateUnitType0(data)



                return unit_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PartUpdateUnitType0 | Unset, data)

        unit = _parse_unit(d.pop("unit", UNSET))


        def _parse_unit_price(data: object) -> float | None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | str | Unset, data)

        unit_price = _parse_unit_price(d.pop("unit_price", UNSET))


        part_update = cls(
            attributes=attributes,
            category=category,
            condition=condition,
            manufacturer=manufacturer,
            minimum_stock=minimum_stock,
            name=name,
            quantity_available=quantity_available,
            unit=unit,
            unit_price=unit_price,
        )


        part_update.additional_properties = d
        return part_update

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
