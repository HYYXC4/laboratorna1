from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.account_out import AccountOut
from ...models.problem import Problem
from ...models.register_request import RegisterRequest
from typing import cast



def _get_kwargs(
    *,
    body: RegisterRequest,

) -> dict[str, Any]:
    headers: dict[str, Any] = {}


    

    

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/auth/register",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> AccountOut | Problem | None:
    if response.status_code == 201:
        response_201 = AccountOut.from_dict(response.json())



        return response_201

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


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[AccountOut | Problem]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,

) -> Response[AccountOut | Problem]:
    """ Реєстрація нового акаунта

     Публічна реєстрація. Роль завжди `user` (замовник); пароль зберігається лише як PBKDF2-хеш. Дубль
    email — 409 `duplicate-resource`.

    Args:
        body (RegisterRequest): Публічна реєстрація: роль завжди `user` (замовник). Example:
            {'email': 'new.customer@example.com', 'full_name': 'Новий Замовник', 'password':
            'password123'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountOut | Problem]
     """


    kwargs = _get_kwargs(
        body=body,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,

) -> AccountOut | Problem | None:
    """ Реєстрація нового акаунта

     Публічна реєстрація. Роль завжди `user` (замовник); пароль зберігається лише як PBKDF2-хеш. Дубль
    email — 409 `duplicate-resource`.

    Args:
        body (RegisterRequest): Публічна реєстрація: роль завжди `user` (замовник). Example:
            {'email': 'new.customer@example.com', 'full_name': 'Новий Замовник', 'password':
            'password123'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountOut | Problem
     """


    return sync_detailed(
        client=client,
body=body,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,

) -> Response[AccountOut | Problem]:
    """ Реєстрація нового акаунта

     Публічна реєстрація. Роль завжди `user` (замовник); пароль зберігається лише як PBKDF2-хеш. Дубль
    email — 409 `duplicate-resource`.

    Args:
        body (RegisterRequest): Публічна реєстрація: роль завжди `user` (замовник). Example:
            {'email': 'new.customer@example.com', 'full_name': 'Новий Замовник', 'password':
            'password123'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AccountOut | Problem]
     """


    kwargs = _get_kwargs(
        body=body,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,

) -> AccountOut | Problem | None:
    """ Реєстрація нового акаунта

     Публічна реєстрація. Роль завжди `user` (замовник); пароль зберігається лише як PBKDF2-хеш. Дубль
    email — 409 `duplicate-resource`.

    Args:
        body (RegisterRequest): Публічна реєстрація: роль завжди `user` (замовник). Example:
            {'email': 'new.customer@example.com', 'full_name': 'Новий Замовник', 'password':
            'password123'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AccountOut | Problem
     """


    return (await asyncio_detailed(
        client=client,
body=body,

    )).parsed
