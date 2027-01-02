from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.account_out import AccountOut
from ...models.admin_users_list_role_type_0 import AdminUsersListRoleType0
from ...models.problem import Problem
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    *,
    role: AdminUsersListRoleType0 | None | Unset = UNSET,
    is_active: bool | None | Unset = UNSET,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    json_role: None | str | Unset
    if isinstance(role, Unset):
        json_role = UNSET
    elif isinstance(role, AdminUsersListRoleType0):
        json_role = role.value
    else:
        json_role = role
    params["role"] = json_role

    json_is_active: bool | None | Unset
    if isinstance(is_active, Unset):
        json_is_active = UNSET
    else:
        json_is_active = is_active
    params["is_active"] = json_is_active

    json_search: None | str | Unset
    if isinstance(search, Unset):
        json_search = UNSET
    else:
        json_search = search
    params["search"] = json_search

    params["limit"] = limit

    params["offset"] = offset


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/admin/users",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Problem | list[AccountOut] | None:
    if response.status_code == 200:
        response_200 = []
        _response_200 = response.json()
        for response_200_item_data in (_response_200):
            response_200_item = AccountOut.from_dict(response_200_item_data)



            response_200.append(response_200_item)

        return response_200

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())



        return response_401

    if response.status_code == 403:
        response_403 = Problem.from_dict(response.json())



        return response_403

    if response.status_code == 422:
        response_422 = Problem.from_dict(response.json())



        return response_422

    if response.status_code == 503:
        response_503 = Problem.from_dict(response.json())



        return response_503

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[Problem | list[AccountOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    role: AdminUsersListRoleType0 | None | Unset = UNSET,
    is_active: bool | None | Unset = UNSET,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[AccountOut]]:
    """ Список акаунтів (admin)

     Усі акаунти з фільтрами за роллю/активністю та підрядком в email/full_name. Хеші паролів ніколи не
    повертаються.

    Args:
        role (AdminUsersListRoleType0 | None | Unset): Фільтр за колонкою role
        is_active (bool | None | Unset): Фільтр за колонкою is_active
        search (None | str | Unset): Підрядок у email або full_name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[AccountOut]]
     """


    kwargs = _get_kwargs(
        role=role,
is_active=is_active,
search=search,
limit=limit,
offset=offset,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    *,
    client: AuthenticatedClient,
    role: AdminUsersListRoleType0 | None | Unset = UNSET,
    is_active: bool | None | Unset = UNSET,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[AccountOut] | None:
    """ Список акаунтів (admin)

     Усі акаунти з фільтрами за роллю/активністю та підрядком в email/full_name. Хеші паролів ніколи не
    повертаються.

    Args:
        role (AdminUsersListRoleType0 | None | Unset): Фільтр за колонкою role
        is_active (bool | None | Unset): Фільтр за колонкою is_active
        search (None | str | Unset): Підрядок у email або full_name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[AccountOut]
     """


    return sync_detailed(
        client=client,
role=role,
is_active=is_active,
search=search,
limit=limit,
offset=offset,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    role: AdminUsersListRoleType0 | None | Unset = UNSET,
    is_active: bool | None | Unset = UNSET,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[AccountOut]]:
    """ Список акаунтів (admin)

     Усі акаунти з фільтрами за роллю/активністю та підрядком в email/full_name. Хеші паролів ніколи не
    повертаються.

    Args:
        role (AdminUsersListRoleType0 | None | Unset): Фільтр за колонкою role
        is_active (bool | None | Unset): Фільтр за колонкою is_active
        search (None | str | Unset): Підрядок у email або full_name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[AccountOut]]
     """


    kwargs = _get_kwargs(
        role=role,
is_active=is_active,
search=search,
limit=limit,
offset=offset,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    *,
    client: AuthenticatedClient,
    role: AdminUsersListRoleType0 | None | Unset = UNSET,
    is_active: bool | None | Unset = UNSET,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[AccountOut] | None:
    """ Список акаунтів (admin)

     Усі акаунти з фільтрами за роллю/активністю та підрядком в email/full_name. Хеші паролів ніколи не
    повертаються.

    Args:
        role (AdminUsersListRoleType0 | None | Unset): Фільтр за колонкою role
        is_active (bool | None | Unset): Фільтр за колонкою is_active
        search (None | str | Unset): Підрядок у email або full_name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[AccountOut]
     """


    return (await asyncio_detailed(
        client=client,
role=role,
is_active=is_active,
search=search,
limit=limit,
offset=offset,

    )).parsed
