from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response

from app.api.common import errors
from app.api.deps import Page, Workshops, current_user, require_admin
from app.schemas.page import PageResponse
from app.schemas.workshop import WorkshopCreate, WorkshopPublic, WorkshopUpdate
from app.services.errors import ConflictError

router = APIRouter(prefix="/workshops", tags=["workshops"])

WorkshopId = Annotated[int, Path(ge=1)]
NOT_FOUND = "майстерня не знайдена"


@router.get("")
async def list_workshops(service: Workshops, page: Page) -> PageResponse[WorkshopPublic]:
    items, total = service.search(page.limit, page.offset)
    return PageResponse[WorkshopPublic](
        items=[WorkshopPublic.model_validate(w) for w in items],
        total=total, limit=page.limit, offset=page.offset,
    )


@router.get("/{workshop_id}", responses=errors(404))
async def get_workshop(workshop_id: WorkshopId, service: Workshops) -> WorkshopPublic:
    workshop = service.get(workshop_id)
    if workshop is None:
        raise HTTPException(404, NOT_FOUND)
    return WorkshopPublic.model_validate(workshop)


@router.post("", status_code=201, responses=errors(401, 409), dependencies=[Depends(current_user)])
async def create_workshop(
    data: WorkshopCreate, service: Workshops, request: Request, response: Response
) -> WorkshopPublic:
    try:
        workshop = service.create(data)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    response.headers["Location"] = request.url_for("get_workshop", workshop_id=workshop.id).path
    return WorkshopPublic.model_validate(workshop)


@router.patch("/{workshop_id}", responses=errors(401, 404, 409), dependencies=[Depends(current_user)])
async def patch_workshop(
    workshop_id: WorkshopId, data: WorkshopUpdate, service: Workshops
) -> WorkshopPublic:
    if not data.model_fields_set:
        raise HTTPException(422, "порожнє тіло запиту")
    try:
        workshop = service.update(workshop_id, data)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    if workshop is None:
        raise HTTPException(404, NOT_FOUND)
    return WorkshopPublic.model_validate(workshop)


@router.delete(
    "/{workshop_id}",
    status_code=204,
    responses=errors(401, 403, 409),
    dependencies=[Depends(require_admin)],
)
async def delete_workshop(workshop_id: WorkshopId, service: Workshops) -> None:
    try:
        service.delete(workshop_id)
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
