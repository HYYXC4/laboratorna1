from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..models.account_create_request_role import AccountCreateRequestRole
from ..types import UNSET, Unset
from typing import cast






T = TypeVar("T", bound="AccountCreateRequest")



@_attrs_define
class AccountCreateRequest:
    """ Створення акаунта адміністратором (з будь-якою роллю).

        Example:
            {'email': 'mechanic@example.com', 'full_name': 'Механік Дільниці', 'password': 'password123', 'role':
                'employee'}

        Attributes:
            email (str):
            password (str):
            full_name (None | str | Unset):
            role (AccountCreateRequestRole | Unset):  Default: AccountCreateRequestRole.USER.
     """

    email: str
    password: str
    full_name: None | str | Unset = UNSET
    role: AccountCreateRequestRole | Unset = AccountCreateRequestRole.USER
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        email = self.email

        password = self.password

        full_name: None | str | Unset
        if isinstance(self.full_name, Unset):
            full_name = UNSET
        else:
            full_name = self.full_name

        role: str | Unset = UNSET
        if not isinstance(self.role, Unset):
            role = self.role.value



        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "email": email,
            "password": password,
        })
        if full_name is not UNSET:
            field_dict["full_name"] = full_name
        if role is not UNSET:
            field_dict["role"] = role

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        email = d.pop("email")

        password = d.pop("password")

        def _parse_full_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        full_name = _parse_full_name(d.pop("full_name", UNSET))


        _role = d.pop("role", UNSET)
        role: AccountCreateRequestRole | Unset
        if isinstance(_role,  Unset):
            role = UNSET
        else:
            role = AccountCreateRequestRole(_role)




        account_create_request = cls(
            email=email,
            password=password,
            full_name=full_name,
            role=role,
        )


        account_create_request.additional_properties = d
        return account_create_request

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
