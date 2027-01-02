from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response

from app.api.common import errors
from app.api.deps import CurrentUser, Issues, Parts, require_admin
from app.api.issue import to_public
from app.schemas.issue import IssuePublic, IssueQuery
from app.schemas.page import PageResponse
from app.schemas.part import PartCreate, PartPublic, PartQuery, PartReplace, PartUpdate
from app.services.errors import ConflictError

router = APIRouter(prefix="/parts", tags=["parts"])
admin_router = APIRouter(prefix="/parts", tags=["parts: admin"], dependencies=[Depends(require_admin)])

PartId = Annotated[int, Path(ge=1)]
NOT_FOUND = "деталь не знайдена"


@router.get("")
async def list_parts(
    service: Parts, params: Annotated[PartQuery, Query()]
) -> PageResponse[PartPublic]:
    items, total = service.search(params)
    return PageResponse[PartPublic](
        items=[PartPublic.model_validate(p) for p in items],
        total=total, limit=params.limit, offset=params.offset,
    )


@router.get("/{part_id}", responses=errors(404))
async def get_part(part_id: PartId, service: Parts) -> PartPublic:
    part = service.get(part_id)
    if part is None:
        raise HTTPException(404, NOT_FOUND)
    return PartPublic.model_validate(part)


@router.get("/{part_id}/issues", responses=errors(404))
async def list_part_issues(
    part_id: PartId, parts: Parts, issues: Issues, params: Annotated[IssueQuery, Query()]
) -> PageResponse[IssuePublic]:
    if parts.get(part_id) is None:
        raise HTTPException(404, NOT_FOUND)
    params = params.model_copy(update={"part_id": part_id})
    items, total = issues.search(params)
    return PageResponse[IssuePublic](
        items=[to_public(i, issues, params.expand) for i in items],
        total=total, limit=params.limit, offset=params.offset,
    )


@router.post("", status_code=201, responses=errors(401, 409))
async def create_part(
    data: PartCreate, service: Parts, user: CurrentUser, request: Request, response: Response
) -> PartPublic:
    try:
        part = service.create(data, user.login)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    response.headers["Location"] = request.url_for("get_part", part_id=part.id).path
    return PartPublic.model_validate(part)


@router.put("/{part_id}", responses=errors(401, 404, 409))
async def replace_part(
    part_id: PartId, data: PartReplace, service: Parts, user: CurrentUser
) -> PartPublic:
    try:
        part = service.replace(part_id, data, user.login)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if part is None:
        raise HTTPException(404, NOT_FOUND)
    return PartPublic.model_validate(part)


@router.patch("/{part_id}", responses=errors(401, 404, 409))
async def patch_part(
    part_id: PartId, data: PartUpdate, service: Parts, user: CurrentUser
) -> PartPublic:
    if not data.model_fields_set:
        raise HTTPException(422, "порожнє тіло запиту")
    try:
        part = service.update(part_id, data, user.login)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if part is None:
        raise HTTPException(404, NOT_FOUND)
    return PartPublic.model_validate(part)


@admin_router.delete("/{part_id}", status_code=204, responses=errors(401, 403, 409))
async def delete_part(part_id: PartId, service: Parts) -> None:
    try:
        service.delete(part_id)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
