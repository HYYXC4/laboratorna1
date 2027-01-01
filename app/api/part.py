from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response

from app.api.deps import CurrentUser, Page, Parts, require_admin
from app.schemas.part import PartCreate, PartPublic, PartUpdate
from app.services.errors import ConflictError

router = APIRouter(prefix="/parts", tags=["parts"])
# усе, що додано сюди, захищене без змін у підписі маршруту
admin_router = APIRouter(prefix="/parts", tags=["parts: admin"], dependencies=[Depends(require_admin)])

PartId = Annotated[int, Path(ge=1)]
NOT_FOUND = "деталь не знайдена"


@router.get("")
async def list_parts(
    service: Parts, page: Page, q: Annotated[str | None, Query(max_length=100)] = None
) -> list[PartPublic]:
    return [PartPublic.model_validate(p) for p in service.search(q, page.limit, page.offset)]


@router.get("/{part_id}", responses={404: {"description": NOT_FOUND}})
async def get_part(part_id: PartId, service: Parts) -> PartPublic:
    part = service.get(part_id)
    if part is None:
        raise HTTPException(404, NOT_FOUND)
    return PartPublic.model_validate(part)


@router.post("", status_code=201, responses={409: {"description": "конфлікт"}})
async def create_part(
    data: PartCreate, service: Parts, user: CurrentUser, request: Request, response: Response
) -> PartPublic:
    try:
        part = service.create(data, user.login)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    response.headers["Location"] = request.url_for("get_part", part_id=part.id).path
    return PartPublic.model_validate(part)


@router.patch("/{part_id}", responses={404: {"description": NOT_FOUND}, 409: {"description": "конфлікт"}})
async def patch_part(part_id: PartId, data: PartUpdate, service: Parts, user: CurrentUser) -> PartPublic:
    if not data.model_fields_set:
        raise HTTPException(400, "порожнє тіло запиту")
    try:
        part = service.update(part_id, data, user.login)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if part is None:
        raise HTTPException(404, NOT_FOUND)
    return PartPublic.model_validate(part)


@admin_router.delete("/{part_id}", status_code=204, responses={404: {"description": NOT_FOUND}})
async def delete_part(part_id: PartId, service: Parts) -> None:
    try:
        deleted = service.delete(part_id)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if not deleted:
        raise HTTPException(404, NOT_FOUND)
