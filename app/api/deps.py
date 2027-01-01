import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, Request

from app.core.config import Settings
from app.repos.delivery import InMemoryDeliveryRepository
from app.repos.part import InMemoryPartRepository
from app.repos.store import Store, UserRecord
from app.repos.supplier import InMemorySupplierRepository
from app.services.delivery import DeliveryService
from app.services.part import PartService
from app.services.supplier import SupplierService

logger = logging.getLogger("uvicorn.error")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_store(request: Request) -> AsyncIterator[Store]:
    # у четвертій роботі тут з'явиться сесія SQLAlchemy
    try:
        yield request.app.state.store
    finally:
        logger.debug("доступ до сховища завершено")


StoreDep = Annotated[Store, Depends(get_store)]


async def current_user(
    store: StoreDep, x_user: Annotated[str | None, Header()] = None
) -> UserRecord:
    user = store.users.get(x_user or "")
    if user is None:
        raise HTTPException(401, "потрібен заголовок X-User з відомим користувачем")
    return user


CurrentUser = Annotated[UserRecord, Depends(current_user)]


async def require_admin(user: CurrentUser) -> None:
    if user.role != "admin":
        raise HTTPException(403, "потрібні права адміністратора")


@dataclass
class Pagination:
    limit: int
    offset: int


async def pagination(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> Pagination:
    return Pagination(limit, offset)


Page = Annotated[Pagination, Depends(pagination)]


async def part_service(store: StoreDep) -> PartService:
    return PartService(InMemoryPartRepository(store), InMemoryDeliveryRepository(store))


async def supplier_service(store: StoreDep) -> SupplierService:
    return SupplierService(InMemorySupplierRepository(store))


async def delivery_service(store: StoreDep) -> DeliveryService:
    return DeliveryService(
        InMemoryDeliveryRepository(store),
        InMemoryPartRepository(store),
        InMemorySupplierRepository(store),
    )


Parts = Annotated[PartService, Depends(part_service)]
Suppliers = Annotated[SupplierService, Depends(supplier_service)]
Deliveries = Annotated[DeliveryService, Depends(delivery_service)]
AppSettings = Annotated[Settings, Depends(get_settings)]
