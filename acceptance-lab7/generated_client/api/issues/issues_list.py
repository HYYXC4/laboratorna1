from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.issue_out import IssueOut
from ...models.issues_list_status_type_0 import IssuesListStatusType0
from ...models.problem import Problem
from ...types import UNSET, Unset
from typing import cast
import datetime



def _get_kwargs(
    *,
    part_id: int | None | Unset = UNSET,
    workshop_id: int | None | Unset = UNSET,
    owner_id: int | None | Unset = UNSET,
    status: IssuesListStatusType0 | None | Unset = UNSET,
    issued_from: datetime.datetime | None | Unset = UNSET,
    issued_to: datetime.datetime | None | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    json_part_id: int | None | Unset
    if isinstance(part_id, Unset):
        json_part_id = UNSET
    else:
        json_part_id = part_id
    params["part_id"] = json_part_id

    json_workshop_id: int | None | Unset
    if isinstance(workshop_id, Unset):
        json_workshop_id = UNSET
    else:
        json_workshop_id = workshop_id
    params["workshop_id"] = json_workshop_id

    json_owner_id: int | None | Unset
    if isinstance(owner_id, Unset):
        json_owner_id = UNSET
    else:
        json_owner_id = owner_id
    params["owner_id"] = json_owner_id

    json_status: None | str | Unset
    if isinstance(status, Unset):
        json_status = UNSET
    elif isinstance(status, IssuesListStatusType0):
        json_status = status.value
    else:
        json_status = status
    params["status"] = json_status

    json_issued_from: None | str | Unset
    if isinstance(issued_from, Unset):
        json_issued_from = UNSET
    elif isinstance(issued_from, datetime.datetime):
        json_issued_from = issued_from.isoformat()
    else:
        json_issued_from = issued_from
    params["issued_from"] = json_issued_from

    json_issued_to: None | str | Unset
    if isinstance(issued_to, Unset):
        json_issued_to = UNSET
    elif isinstance(issued_to, datetime.datetime):
        json_issued_to = issued_to.isoformat()
    else:
        json_issued_to = issued_to
    params["issued_to"] = json_issued_to

    params["limit"] = limit

    params["offset"] = offset


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/issues",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Problem | list[IssueOut] | None:
    if response.status_code == 200:
        response_200 = []
        _response_200 = response.json()
        for response_200_item_data in (_response_200):
            response_200_item = IssueOut.from_dict(response_200_item_data)



            response_200.append(response_200_item)

        return response_200

    if response.status_code == 401:
        response_401 = Problem.from_dict(response.json())



        return response_401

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


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[Problem | list[IssueOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    part_id: int | None | Unset = UNSET,
    workshop_id: int | None | Unset = UNSET,
    owner_id: int | None | Unset = UNSET,
    status: IssuesListStatusType0 | None | Unset = UNSET,
    issued_from: datetime.datetime | None | Unset = UNSET,
    issued_to: datetime.datetime | None | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[IssueOut]]:
    """ Список заявок на видачу

     Заявки з вкладеними деталлю та цехом. Замовник (`user`) бачить лише власні (`owner_id = я` умовою в
    SQL), персонал — усі. Фільтри: part/workshop/owner, статус open/returned, період issued_at.

    Args:
        part_id (int | None | Unset): Фільтр за колонкою part_id
        workshop_id (int | None | Unset): Фільтр за колонкою workshop_id
        owner_id (int | None | Unset): Фільтр за колонкою owner_id (для замовника — лише власні)
        status (IssuesListStatusType0 | None | Unset): open — returned_at IS NULL; returned —
            returned_at IS NOT NULL
        issued_from (datetime.datetime | None | Unset): issued_at >= issued_from
        issued_to (datetime.datetime | None | Unset): issued_at <= issued_to
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[IssueOut]]
     """


    kwargs = _get_kwargs(
        part_id=part_id,
workshop_id=workshop_id,
owner_id=owner_id,
status=status,
issued_from=issued_from,
issued_to=issued_to,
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
    part_id: int | None | Unset = UNSET,
    workshop_id: int | None | Unset = UNSET,
    owner_id: int | None | Unset = UNSET,
    status: IssuesListStatusType0 | None | Unset = UNSET,
    issued_from: datetime.datetime | None | Unset = UNSET,
    issued_to: datetime.datetime | None | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[IssueOut] | None:
    """ Список заявок на видачу

     Заявки з вкладеними деталлю та цехом. Замовник (`user`) бачить лише власні (`owner_id = я` умовою в
    SQL), персонал — усі. Фільтри: part/workshop/owner, статус open/returned, період issued_at.

    Args:
        part_id (int | None | Unset): Фільтр за колонкою part_id
        workshop_id (int | None | Unset): Фільтр за колонкою workshop_id
        owner_id (int | None | Unset): Фільтр за колонкою owner_id (для замовника — лише власні)
        status (IssuesListStatusType0 | None | Unset): open — returned_at IS NULL; returned —
            returned_at IS NOT NULL
        issued_from (datetime.datetime | None | Unset): issued_at >= issued_from
        issued_to (datetime.datetime | None | Unset): issued_at <= issued_to
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[IssueOut]
     """


    return sync_detailed(
        client=client,
part_id=part_id,
workshop_id=workshop_id,
owner_id=owner_id,
status=status,
issued_from=issued_from,
issued_to=issued_to,
limit=limit,
offset=offset,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    part_id: int | None | Unset = UNSET,
    workshop_id: int | None | Unset = UNSET,
    owner_id: int | None | Unset = UNSET,
    status: IssuesListStatusType0 | None | Unset = UNSET,
    issued_from: datetime.datetime | None | Unset = UNSET,
    issued_to: datetime.datetime | None | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Response[Problem | list[IssueOut]]:
    """ Список заявок на видачу

     Заявки з вкладеними деталлю та цехом. Замовник (`user`) бачить лише власні (`owner_id = я` умовою в
    SQL), персонал — усі. Фільтри: part/workshop/owner, статус open/returned, період issued_at.

    Args:
        part_id (int | None | Unset): Фільтр за колонкою part_id
        workshop_id (int | None | Unset): Фільтр за колонкою workshop_id
        owner_id (int | None | Unset): Фільтр за колонкою owner_id (для замовника — лише власні)
        status (IssuesListStatusType0 | None | Unset): open — returned_at IS NULL; returned —
            returned_at IS NOT NULL
        issued_from (datetime.datetime | None | Unset): issued_at >= issued_from
        issued_to (datetime.datetime | None | Unset): issued_at <= issued_to
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Problem | list[IssueOut]]
     """


    kwargs = _get_kwargs(
        part_id=part_id,
workshop_id=workshop_id,
owner_id=owner_id,
status=status,
issued_from=issued_from,
issued_to=issued_to,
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
    part_id: int | None | Unset = UNSET,
    workshop_id: int | None | Unset = UNSET,
    owner_id: int | None | Unset = UNSET,
    status: IssuesListStatusType0 | None | Unset = UNSET,
    issued_from: datetime.datetime | None | Unset = UNSET,
    issued_to: datetime.datetime | None | Unset = UNSET,
    limit: int | Unset = 100,
    offset: int | Unset = 0,

) -> Problem | list[IssueOut] | None:
    """ Список заявок на видачу

     Заявки з вкладеними деталлю та цехом. Замовник (`user`) бачить лише власні (`owner_id = я` умовою в
    SQL), персонал — усі. Фільтри: part/workshop/owner, статус open/returned, період issued_at.

    Args:
        part_id (int | None | Unset): Фільтр за колонкою part_id
        workshop_id (int | None | Unset): Фільтр за колонкою workshop_id
        owner_id (int | None | Unset): Фільтр за колонкою owner_id (для замовника — лише власні)
        status (IssuesListStatusType0 | None | Unset): open — returned_at IS NULL; returned —
            returned_at IS NOT NULL
        issued_from (datetime.datetime | None | Unset): issued_at >= issued_from
        issued_to (datetime.datetime | None | Unset): issued_at <= issued_to
        limit (int | Unset):  Default: 100.
        offset (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Problem | list[IssueOut]
     """


    return (await asyncio_detailed(
        client=client,
part_id=part_id,
workshop_id=workshop_id,
owner_id=owner_id,
status=status,
issued_from=issued_from,
issued_to=issued_to,
limit=limit,
offset=offset,

    )).parsed
