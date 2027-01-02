from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.part_out import PartOut
from ...models.problem import Problem
from typing import cast



def _get_kwargs(
    part_id: int,

) -> dict[str, Any]:
    

    

    

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/parts/{part_id}".format(part_id=quote(str(part_id), safe=""),),
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> PartOut | Problem | None:
    if response.status_code == 200:
        response_200 = PartOut.from_dict(response.json())



        return response_200

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())



        return response_401

    if response.status_code == 404:
        response_404 = Problem.from_dict(response.json())



        return response_404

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


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[PartOut | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    part_id: int,
    *,
    client: AuthenticatedClient,

) -> Response[PartOut | Problem]:
    """ Деталь за id (v1)

     Одна деталь у схемі v1 (`quantity_available` + сумісно додана `unit`). Заголовки
    `Deprecation`/`Sunset`; після Sunset — 410 Gone.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[PartOut | Problem]
     """


    kwargs = _get_kwargs(
        part_id=part_id,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    part_id: int,
    *,
    client: AuthenticatedClient,

) -> PartOut | Problem | None:
    """ Деталь за id (v1)

     Одна деталь у схемі v1 (`quantity_available` + сумісно додана `unit`). Заголовки
    `Deprecation`/`Sunset`; після Sunset — 410 Gone.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        PartOut | Problem
     """


    return sync_detailed(
        part_id=part_id,
client=client,

    ).parsed

async def asyncio_detailed(
    part_id: int,
    *,
    client: AuthenticatedClient,

) -> Response[PartOut | Problem]:
    """ Деталь за id (v1)

     Одна деталь у схемі v1 (`quantity_available` + сумісно додана `unit`). Заголовки
    `Deprecation`/`Sunset`; після Sunset — 410 Gone.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[PartOut | Problem]
     """


    kwargs = _get_kwargs(
        part_id=part_id,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    part_id: int,
    *,
    client: AuthenticatedClient,

) -> PartOut | Problem | None:
    """ Деталь за id (v1)

     Одна деталь у схемі v1 (`quantity_available` + сумісно додана `unit`). Заголовки
    `Deprecation`/`Sunset`; після Sunset — 410 Gone.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        PartOut | Problem
     """


    return (await asyncio_detailed(
        part_id=part_id,
client=client,

    )).parsed
