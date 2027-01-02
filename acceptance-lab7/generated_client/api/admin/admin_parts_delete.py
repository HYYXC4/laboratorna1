from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.problem import Problem
from typing import cast



def _get_kwargs(
    part_id: int,

) -> dict[str, Any]:
    

    

    

    _kwargs: dict[str, Any] = {
        "method": "delete",
        "url": "/admin/parts/{part_id}".format(part_id=quote(str(part_id), safe=""),),
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Any | Problem | None:
    if response.status_code == 204:
        response_204 = cast(Any, None)
        return response_204

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())



        return response_401

    if response.status_code == 403:
        response_403 = Problem.from_dict(response.json())



        return response_403

    if response.status_code == 404:
        response_404 = Problem.from_dict(response.json())



        return response_404

    if response.status_code == 409:
        response_409 = Problem.from_dict(response.json())



        return response_409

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


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[Any | Problem]:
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

) -> Response[Any | Problem]:
    """ Видалити деталь (admin)

     Видаляє позицію номенклатури. Деталь із видачами видалити не можна (RESTRICT) — 409. Успішно — 204
    без тіла.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Problem]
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

) -> Any | Problem | None:
    """ Видалити деталь (admin)

     Видаляє позицію номенклатури. Деталь із видачами видалити не можна (RESTRICT) — 409. Успішно — 204
    без тіла.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Problem
     """


    return sync_detailed(
        part_id=part_id,
client=client,

    ).parsed

async def asyncio_detailed(
    part_id: int,
    *,
    client: AuthenticatedClient,

) -> Response[Any | Problem]:
    """ Видалити деталь (admin)

     Видаляє позицію номенклатури. Деталь із видачами видалити не можна (RESTRICT) — 409. Успішно — 204
    без тіла.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Problem]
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

) -> Any | Problem | None:
    """ Видалити деталь (admin)

     Видаляє позицію номенклатури. Деталь із видачами видалити не можна (RESTRICT) — 409. Успішно — 204
    без тіла.

    Args:
        part_id (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Problem
     """


    return (await asyncio_detailed(
        part_id=part_id,
client=client,

    )).parsed
