from fastapi import APIRouter, Depends

from app.api.deps import Page, Suppliers, current_user
from app.schemas.supplier import SupplierCreate, SupplierPublic

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


@router.get("")
async def list_suppliers(service: Suppliers, page: Page) -> list[SupplierPublic]:
    return [SupplierPublic.model_validate(s) for s in service.list(page.limit, page.offset)]


@router.post("", status_code=201, dependencies=[Depends(current_user)])
async def create_supplier(data: SupplierCreate, service: Suppliers) -> SupplierPublic:
    return SupplierPublic.model_validate(service.create(data))
