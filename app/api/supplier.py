from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response

from app.api.common import errors
from app.api.deps import Page, Suppliers, current_user
from app.schemas.supplier import SupplierCreate, SupplierPublic
from app.schemas.page import PageResponse

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


@router.get("")
async def list_suppliers(service: Suppliers, page: Page) -> PageResponse[SupplierPublic]:
    items, total = service.search(page.limit, page.offset)
    return PageResponse[SupplierPublic](
        items=[SupplierPublic.model_validate(i) for i in items],
        total=total, limit=page.limit, offset=page.offset,
    )


@router.get("/{supplier_id}", responses=errors(404))
async def get_supplier(supplier_id: Annotated[int, Path(ge=1)], service: Suppliers) -> SupplierPublic:
    record = service.get(supplier_id)
    if record is None:
        raise HTTPException(404, "постачальник: не знайдено")
    return SupplierPublic.model_validate(record)


@router.post("", status_code=201, responses=errors(401), dependencies=[Depends(current_user)])
async def create_supplier(
    data: SupplierCreate, service: Suppliers, request: Request, response: Response
) -> SupplierPublic:
    record = service.create(data)
    response.headers["Location"] = request.url_for("get_supplier", supplier_id=record.id).path
    return SupplierPublic.model_validate(record)
