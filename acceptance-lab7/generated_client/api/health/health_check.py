from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.health_check_response_health_check import HealthCheckResponseHealthCheck
from typing import cast



def _get_kwargs(
    
) -> dict[str, Any]:
    

    

    

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/health",
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> HealthCheckResponseHealthCheck | None:
    if response.status_code == 200:
        response_200 = HealthCheckResponseHealthCheck.from_dict(response.json())



        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[HealthCheckResponseHealthCheck]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,

) -> Response[HealthCheckResponseHealthCheck]:
    """ Перевірка живості сервісу

     Публічний маршрут без авторизації: повертає `{"status": "ok"}`, якщо застосунок відповідає.
    Заголовок `X-Request-ID` додає middleware.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[HealthCheckResponseHealthCheck]
     """


    kwargs = _get_kwargs(
        
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    *,
    client: AuthenticatedClient | Client,

) -> HealthCheckResponseHealthCheck | None:
    """ Перевірка живості сервісу

     Публічний маршрут без авторизації: повертає `{"status": "ok"}`, якщо застосунок відповідає.
    Заголовок `X-Request-ID` додає middleware.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        HealthCheckResponseHealthCheck
     """


    return sync_detailed(
        client=client,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,

) -> Response[HealthCheckResponseHealthCheck]:
    """ Перевірка живості сервісу

     Публічний маршрут без авторизації: повертає `{"status": "ok"}`, якщо застосунок відповідає.
    Заголовок `X-Request-ID` додає middleware.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[HealthCheckResponseHealthCheck]
     """


    kwargs = _get_kwargs(
        
    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    *,
    client: AuthenticatedClient | Client,

) -> HealthCheckResponseHealthCheck | None:
    """ Перевірка живості сервісу

     Публічний маршрут без авторизації: повертає `{"status": "ok"}`, якщо застосунок відповідає.
    Заголовок `X-Request-ID` додає middleware.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        HealthCheckResponseHealthCheck
     """


    return (await asyncio_detailed(
        client=client,

    )).parsed
