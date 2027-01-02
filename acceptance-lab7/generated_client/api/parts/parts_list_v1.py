from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.part_out import PartOut
from ...models.parts_list_v1_condition_type_0 import PartsListV1ConditionType0
from ...models.problem import Problem
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    *,
    category: None | str | Unset = UNSET,
    manufacturer: None | str | Unset = UNSET,
    condition: None | PartsListV1ConditionType0 | Unset = UNSET,
    min_quantity: int | None | Unset = UNSET,
    max_quantity: int | None | Unset = UNSET,
    low_stock_only: bool | Unset = False,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    json_category: None | str | Unset
    if isinstance(category, Unset):
        json_category = UNSET
    else:
        json_category = category
    params["category"] = json_category

    json_manufacturer: None | str | Unset
    if isinstance(manufacturer, Unset):
        json_manufacturer = UNSET
    else:
        json_manufacturer = manufacturer
    params["manufacturer"] = json_manufacturer

    json_condition: None | str | Unset
    if isinstance(condition, Unset):
        json_condition = UNSET
    elif isinstance(condition, PartsListV1ConditionType0):
        json_condition = condition.value
    else:
        json_condition = condition
    params["condition"] = json_condition

    json_min_quantity: int | None | Unset
    if isinstance(min_quantity, Unset):
        json_min_quantity = UNSET
    else:
        json_min_quantity = min_quantity
    params["min_quantity"] = json_min_quantity

    json_max_quantity: int | None | Unset
    if isinstance(max_quantity, Unset):
        json_max_quantity = UNSET
    else:
        json_max_quantity = max_quantity
    params["max_quantity"] = json_max_quantity

    params["low_stock_only"] = low_stock_only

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
        "url": "/parts",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Problem | list[PartOut] | None:
    if response.status_code == 200:
        response_200 = []
        _response_200 = response.json()
        for response_200_item_data in (_response_200):
            response_200_item = PartOut.from_dict(response_200_item_data)



            response_200.append(response_200_item)

        return response_200

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())



        return response_401

    if response.status_code == 410:
        response_410 = Problem.from_dict(response.json())



        return response_410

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


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[Problem | list[PartOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    category: None | str | Unset = UNSET,
    manufacturer: None | str | Unset = UNSET,
    condition: None | PartsListV1ConditionType0 | Unset = UNSET,
    min_quantity: int | None | Unset = UNSET,
    max_quantity: int | None | Unset = UNSET,
    low_stock_only: bool | Unset = False,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[PartOut]]:
    """ Список деталей (v1)

     Каталог деталей версії v1 з фільтрами за колонками (`category`, `manufacturer`, `condition`,
    кількість, підрядок у sku/name). Відповідь несе заголовки `Deprecation`/`Sunset`; після Sunset — 410
    Gone.

    Args:
        category (None | str | Unset): Фільтр за колонкою category
        manufacturer (None | str | Unset): Фільтр за колонкою manufacturer
        condition (None | PartsListV1ConditionType0 | Unset): Фільтр за колонкою condition
            (міграція 0002)
        min_quantity (int | None | Unset): quantity_available >= min_quantity
        max_quantity (int | None | Unset): quantity_available <= max_quantity
        low_stock_only (bool | Unset): quantity_available <= minimum_stock Default: False.
        search (None | str | Unset): Підрядок у sku або name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[PartOut]]
     """


    kwargs = _get_kwargs(
        category=category,
manufacturer=manufacturer,
condition=condition,
min_quantity=min_quantity,
max_quantity=max_quantity,
low_stock_only=low_stock_only,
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
    category: None | str | Unset = UNSET,
    manufacturer: None | str | Unset = UNSET,
    condition: None | PartsListV1ConditionType0 | Unset = UNSET,
    min_quantity: int | None | Unset = UNSET,
    max_quantity: int | None | Unset = UNSET,
    low_stock_only: bool | Unset = False,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[PartOut] | None:
    """ Список деталей (v1)

     Каталог деталей версії v1 з фільтрами за колонками (`category`, `manufacturer`, `condition`,
    кількість, підрядок у sku/name). Відповідь несе заголовки `Deprecation`/`Sunset`; після Sunset — 410
    Gone.

    Args:
        category (None | str | Unset): Фільтр за колонкою category
        manufacturer (None | str | Unset): Фільтр за колонкою manufacturer
        condition (None | PartsListV1ConditionType0 | Unset): Фільтр за колонкою condition
            (міграція 0002)
        min_quantity (int | None | Unset): quantity_available >= min_quantity
        max_quantity (int | None | Unset): quantity_available <= max_quantity
        low_stock_only (bool | Unset): quantity_available <= minimum_stock Default: False.
        search (None | str | Unset): Підрядок у sku або name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[PartOut]
     """


    return sync_detailed(
        client=client,
category=category,
manufacturer=manufacturer,
condition=condition,
min_quantity=min_quantity,
max_quantity=max_quantity,
low_stock_only=low_stock_only,
search=search,
limit=limit,
offset=offset,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    category: None | str | Unset = UNSET,
    manufacturer: None | str | Unset = UNSET,
    condition: None | PartsListV1ConditionType0 | Unset = UNSET,
    min_quantity: int | None | Unset = UNSET,
    max_quantity: int | None | Unset = UNSET,
    low_stock_only: bool | Unset = False,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[PartOut]]:
    """ Список деталей (v1)

     Каталог деталей версії v1 з фільтрами за колонками (`category`, `manufacturer`, `condition`,
    кількість, підрядок у sku/name). Відповідь несе заголовки `Deprecation`/`Sunset`; після Sunset — 410
    Gone.

    Args:
        category (None | str | Unset): Фільтр за колонкою category
        manufacturer (None | str | Unset): Фільтр за колонкою manufacturer
        condition (None | PartsListV1ConditionType0 | Unset): Фільтр за колонкою condition
            (міграція 0002)
        min_quantity (int | None | Unset): quantity_available >= min_quantity
        max_quantity (int | None | Unset): quantity_available <= max_quantity
        low_stock_only (bool | Unset): quantity_available <= minimum_stock Default: False.
        search (None | str | Unset): Підрядок у sku або name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[PartOut]]
     """


    kwargs = _get_kwargs(
        category=category,
manufacturer=manufacturer,
condition=condition,
min_quantity=min_quantity,
max_quantity=max_quantity,
low_stock_only=low_stock_only,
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
    category: None | str | Unset = UNSET,
    manufacturer: None | str | Unset = UNSET,
    condition: None | PartsListV1ConditionType0 | Unset = UNSET,
    min_quantity: int | None | Unset = UNSET,
    max_quantity: int | None | Unset = UNSET,
    low_stock_only: bool | Unset = False,
    search: None | str | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[PartOut] | None:
    """ Список деталей (v1)

     Каталог деталей версії v1 з фільтрами за колонками (`category`, `manufacturer`, `condition`,
    кількість, підрядок у sku/name). Відповідь несе заголовки `Deprecation`/`Sunset`; після Sunset — 410
    Gone.

    Args:
        category (None | str | Unset): Фільтр за колонкою category
        manufacturer (None | str | Unset): Фільтр за колонкою manufacturer
        condition (None | PartsListV1ConditionType0 | Unset): Фільтр за колонкою condition
            (міграція 0002)
        min_quantity (int | None | Unset): quantity_available >= min_quantity
        max_quantity (int | None | Unset): quantity_available <= max_quantity
        low_stock_only (bool | Unset): quantity_available <= minimum_stock Default: False.
        search (None | str | Unset): Підрядок у sku або name
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[PartOut]
     """


    return (await asyncio_detailed(
        client=client,
category=category,
manufacturer=manufacturer,
condition=condition,
min_quantity=min_quantity,
max_quantity=max_quantity,
low_stock_only=low_stock_only,
search=search,
limit=limit,
offset=offset,

    )).parsed
