from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Query, Request, Response

from app.api.common import errors
from app.api.deps import CurrentUser, Issues
from app.schemas.issue import IssueCreate, IssuePublic, IssueQuery, IssueUpdate
from app.schemas.page import PageResponse
from app.schemas.part import PartPublic
from app.services.errors import ConflictError, ForbiddenError, NotFoundError
from app.services.issue import IssueService

router = APIRouter(prefix="/issues", tags=["issues"])

IssueId = Annotated[int, Path(ge=1)]


def to_public(record: object, service: IssueService, expand: str | None) -> IssuePublic:
    result = IssuePublic.model_validate(record)
    if expand == "part":
        result.part = PartPublic.model_validate(service.part(result.part_id))
    return result


@router.get("")
async def list_issues(
    service: Issues, params: Annotated[IssueQuery, Query()]
) -> PageResponse[IssuePublic]:
    items, total = service.search(params)
    return PageResponse[IssuePublic](
        items=[to_public(i, service, params.expand) for i in items],
        total=total, limit=params.limit, offset=params.offset,
    )


@router.get("/{issue_id}", responses=errors(404))
async def get_issue(issue_id: IssueId, service: Issues) -> IssuePublic:
    record = service.get(issue_id)
    if record is None:
        raise HTTPException(404, "видача не знайдена")
    return IssuePublic.model_validate(record)


@router.post("", status_code=201, responses=errors(401, 404, 409))
async def create_issue(
    data: IssueCreate,
    service: Issues,
    user: CurrentUser,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
) -> IssuePublic:
    try:
        record = service.create(data, user.login, idempotency_key)
    except NotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    response.headers["Location"] = request.url_for("get_issue", issue_id=record.id).path
    return IssuePublic.model_validate(record)


@router.patch("/{issue_id}", responses=errors(401, 403, 404, 409))
async def close_issue(
    issue_id: IssueId, data: IssueUpdate, service: Issues, user: CurrentUser
) -> IssuePublic:
    try:
        record = service.close(issue_id, data, user.login, user.role)
    except ForbiddenError as error:
        raise HTTPException(403, str(error)) from error
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if record is None:
        raise HTTPException(404, "видача не знайдена")
    return IssuePublic.model_validate(record)
