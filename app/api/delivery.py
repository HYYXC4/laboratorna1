from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import Deliveries, Page, current_user
from app.schemas.delivery import DeliveryCreate, DeliveryPublic
from app.services.errors import ConflictError, NotFoundError

router = APIRouter(prefix="/deliveries", tags=["deliveries"])


@router.get("")
async def list_deliveries(service: Deliveries, page: Page) -> list[DeliveryPublic]:
    return [DeliveryPublic.model_validate(d) for d in service.list(page.limit, page.offset)]


@router.post("", status_code=201, dependencies=[Depends(current_user)])
async def create_delivery(data: DeliveryCreate, service: Deliveries) -> DeliveryPublic:
    try:
        delivery = service.create(data)
    except NotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    return DeliveryPublic.model_validate(delivery)
