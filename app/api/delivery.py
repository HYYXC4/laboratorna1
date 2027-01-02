from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response

from app.api.common import errors
from app.api.deps import Page, Deliveries, current_user
from app.schemas.delivery import DeliveryCreate, DeliveryPublic
from app.schemas.page import PageResponse
from app.services.errors import ConflictError, NotFoundError

router = APIRouter(prefix="/deliveries", tags=["deliveries"])


@router.get("")
async def list_deliveries(service: Deliveries, page: Page) -> PageResponse[DeliveryPublic]:
    items, total = service.search(page.limit, page.offset)
    return PageResponse[DeliveryPublic](
        items=[DeliveryPublic.model_validate(i) for i in items],
        total=total, limit=page.limit, offset=page.offset,
    )


@router.get("/{delivery_id}", responses=errors(404))
async def get_delivery(delivery_id: Annotated[int, Path(ge=1)], service: Deliveries) -> DeliveryPublic:
    record = service.get(delivery_id)
    if record is None:
        raise HTTPException(404, "постачання: не знайдено")
    return DeliveryPublic.model_validate(record)


@router.post("", status_code=201, responses=errors(401, 404, 409), dependencies=[Depends(current_user)])
async def create_delivery(
    data: DeliveryCreate, service: Deliveries, request: Request, response: Response
) -> DeliveryPublic:
    try:
        record = service.create(data)
    except NotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    response.headers["Location"] = request.url_for("get_delivery", delivery_id=record.id).path
    return DeliveryPublic.model_validate(record)
