"""HTTP API складу автозапчастин (FastAPI), лабораторні 4–6.

Лабораторна 6:
* усі помилки — єдиний формат Problem (`application/problem+json`),
  обробники та middleware із `X-Request-ID` зареєстровано в `app/errors.py`;
* ресурс `Part` версіоновано: v1 (існуючі маршрути `/parts`) отримала сумісну
  зміну — нове поле `unit`; заголовки `Deprecation`/`Sunset` оголошують план
  виведення, після Sunset v1 відповідає 410 Gone;
* v2 (`/v2/parts`) — несумісна зміна схеми: кількість та одиниця окремими
  полями `quantity` і `unit` замість v1 `quantity_available`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, FastAPI, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_parts_v1_deprecation_date, get_parts_v1_sunset
from app.db import get_db
from app.deps import get_current_claims, get_current_user, require_role
from app.errors import (
    ConflictError,
    DuplicateResourceError,
    FieldError,
    GoneError,
    NotFoundError,
    RequestIdMiddleware,
    ValidationProblemError,
    register_error_handlers,
)
from app.models import ROLE_EMPLOYEE, Account, Part, PartIssue, Workshop
from app.repositories import AccountRepository, IssueRepository, PartRepository, WorkshopRepository
from app.schemas import (
    AccountCreateRequest,
    AccountOut,
    AccountUpdateRequest,
    IssueCreate,
    IssueOut,
    IssueReturn,
    IssueUpdate,
    LoginRequest,
    LogoutRequest,
    PartCreate,
    PartOut,
    PartUpdate,
    PartV2Out,
    RefreshRequest,
    RegisterRequest,
    SummaryOut,
    TokenPairOut,
    WorkshopCreate,
    WorkshopOut,
)
from app.services import AuthService, IssueService

app = FastAPI(title="Склад автозапчастин", version="3.0.0")
app.add_middleware(RequestIdMiddleware)
register_error_handlers(app)

auth_router = APIRouter(prefix="/auth", tags=["Аутентифікація"])
protected_router = APIRouter(dependencies=[Depends(get_current_user)], tags=["Дані складу"])
admin_router = APIRouter(
    prefix="/admin",
    tags=["Адміністрування"],
    dependencies=[Depends(require_role("admin"))],
)
staff_router = APIRouter(
    tags=["Зведення"], dependencies=[Depends(require_role(ROLE_EMPLOYEE, "admin"))]
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# -- Версіонування ресурсу Part (лабораторна 6) --------------------------------


def _http_date(moment: datetime) -> str:
    return format_datetime(moment.astimezone(timezone.utc), usegmt=True)


def _add_v1_deprecation_headers(response: Response) -> None:
    response.headers["Deprecation"] = _http_date(get_parts_v1_deprecation_date())
    response.headers["Sunset"] = _http_date(get_parts_v1_sunset())
    response.headers["Link"] = '</v2/parts>; rel="successor-version"'


def _ensure_v1_parts_active() -> None:
    sunset = get_parts_v1_sunset()
    if datetime.now(timezone.utc) >= sunset:
        raise GoneError(
            "Версію v1 ресурсу parts виведено з експлуатації. Використовуйте /v2/parts",
            successor_version="/v2/parts",
            sunset=_http_date(sunset),
        )


def _to_part_v2(part: Part) -> PartV2Out:
    return PartV2Out(
        id=part.id,
        sku=part.sku,
        name=part.name,
        category=part.category,
        manufacturer=part.manufacturer,
        condition=part.condition,
        quantity=part.quantity_available,
        unit=part.unit,
        minimum_stock=part.minimum_stock,
        unit_price=part.unit_price,
        attributes=part.attributes,
        created_at=part.created_at,
    )


# -- Аутентифікація ----------------------------------------------------------


@auth_router.post("/register", response_model=AccountOut, status_code=201)
def register(payload: RegisterRequest, session: Session = Depends(get_db)) -> Account:
    """Публічна реєстрація: роль завжди `user` (замовник), пароль хешується."""
    return AuthService(session).register(
        email=payload.email, password=payload.password, full_name=payload.full_name
    )


@auth_router.post("/login", response_model=TokenPairOut)
def login(payload: LoginRequest, session: Session = Depends(get_db)) -> dict:
    return AuthService(session).login(email=payload.email, password=payload.password)


@auth_router.post("/refresh", response_model=TokenPairOut)
def refresh(payload: RefreshRequest, session: Session = Depends(get_db)) -> dict:
    return AuthService(session).refresh(refresh_token=payload.refresh_token)


@auth_router.post("/logout", status_code=204)
def logout(
    payload: LogoutRequest | None = Body(default=None),
    claims: dict[str, Any] = Depends(get_current_claims),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    AuthService(session).logout(
        user=current_user,
        access_claims=claims,
        refresh_token=payload.refresh_token if payload else None,
    )
    return Response(status_code=204)


@auth_router.get("/me", response_model=AccountOut)
def me(current_user: Account = Depends(get_current_user)) -> Account:
    return current_user


# -- Деталі v1: читання автентифікованим, із Deprecation/Sunset ----------------


@protected_router.get("/parts", response_model=list[PartOut])
def list_parts(
    response: Response,
    category: str | None = Query(None, description="Фільтр за колонкою category"),
    manufacturer: str | None = Query(None, description="Фільтр за колонкою manufacturer"),
    condition: Literal["new", "used", "refurbished"] | None = Query(
        None, description="Фільтр за колонкою condition (міграція 0002)"
    ),
    min_quantity: int | None = Query(None, description="quantity_available >= min_quantity"),
    max_quantity: int | None = Query(None, description="quantity_available <= max_quantity"),
    low_stock_only: bool = Query(False, description="quantity_available <= minimum_stock"),
    search: str | None = Query(None, description="Підрядок у sku або name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Part]:
    _ensure_v1_parts_active()
    _add_v1_deprecation_headers(response)
    return PartRepository(session).list(
        category=category,
        manufacturer=manufacturer,
        condition=condition,
        min_quantity=min_quantity,
        max_quantity=max_quantity,
        low_stock_only=low_stock_only,
        search=search,
        limit=limit,
        offset=offset,
    )


@protected_router.get("/parts/{part_id}", response_model=PartOut)
def get_part(
    response: Response, part_id: int, session: Session = Depends(get_db)
) -> Part:
    _ensure_v1_parts_active()
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    return part


# -- Деталі v2: несумісна схема (quantity і unit — окремими полями) -----------


@protected_router.get("/v2/parts", response_model=list[PartV2Out])
def list_parts_v2(
    category: str | None = Query(None, description="Фільтр за колонкою category"),
    manufacturer: str | None = Query(None, description="Фільтр за колонкою manufacturer"),
    condition: Literal["new", "used", "refurbished"] | None = Query(None),
    min_quantity: int | None = Query(None, description="quantity >= min_quantity"),
    max_quantity: int | None = Query(None, description="quantity <= max_quantity"),
    search: str | None = Query(None, description="Підрядок у sku або name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[PartV2Out]:
    parts = PartRepository(session).list(
        category=category,
        manufacturer=manufacturer,
        condition=condition,
        min_quantity=min_quantity,
        max_quantity=max_quantity,
        search=search,
        limit=limit,
        offset=offset,
    )
    return [_to_part_v2(part) for part in parts]


@protected_router.get("/v2/parts/{part_id}", response_model=PartV2Out)
def get_part_v2(part_id: int, session: Session = Depends(get_db)) -> PartV2Out:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    return _to_part_v2(part)


# -- Цехи: читання — усім автентифікованим ------------------------------------


@protected_router.get("/workshops", response_model=list[WorkshopOut])
def list_workshops(
    is_active: bool | None = Query(None, description="Фільтр за колонкою is_active"),
    search: str | None = Query(None, description="Підрядок у code, name або responsible_person"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Workshop]:
    return WorkshopRepository(session).list(
        is_active=is_active, search=search, limit=limit, offset=offset
    )


@protected_router.get("/workshops/{workshop_id}", response_model=WorkshopOut)
def get_workshop(workshop_id: int, session: Session = Depends(get_db)) -> Workshop:
    workshop = WorkshopRepository(session).get_by_id(workshop_id)
    if workshop is None:
        raise NotFoundError(resource="workshop", resource_id=workshop_id)
    return workshop


# -- Видачі (заявки): доступ за власником — умовою в SQL-запиті ----------------


@protected_router.get("/issues", response_model=list[IssueOut])
def list_issues(
    part_id: int | None = Query(None, description="Фільтр за колонкою part_id"),
    workshop_id: int | None = Query(None, description="Фільтр за колонкою workshop_id"),
    owner_id: int | None = Query(
        None, description="Фільтр за колонкою owner_id (для замовника — лише власні)"
    ),
    status: Literal["open", "returned"] | None = Query(
        None, description="open — returned_at IS NULL; returned — returned_at IS NOT NULL"
    ),
    issued_from: datetime | None = Query(None, description="issued_at >= issued_from"),
    issued_to: datetime | None = Query(None, description="issued_at <= issued_to"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> list[PartIssue]:
    return IssueRepository(session).list(
        actor=current_user,
        part_id=part_id,
        workshop_id=workshop_id,
        owner_id=owner_id,
        status=status,
        issued_from=issued_from,
        issued_to=issued_to,
        limit=limit,
        offset=offset,
    )


@protected_router.get("/issues/{issue_id}", response_model=IssueOut)
def get_issue(
    issue_id: int,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    issue = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    if issue is None:
        raise NotFoundError(
            detail=f"видача id={issue_id} не знайдена",
            resource="part_issue",
            resource_id=issue_id,
        )
    return issue


@protected_router.post("/issues", response_model=IssueOut, status_code=201)
def create_issue(
    payload: IssueCreate,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    issue = IssueService(session).issue_part(
        part_id=payload.part_id,
        workshop_id=payload.workshop_id,
        quantity=payload.quantity,
        issued_at=payload.issued_at,
        owner_id=payload.owner_id,
        actor=current_user,
    )
    created = IssueRepository(session).get_with_nested(issue.id, actor=current_user)
    assert created is not None
    return created


@protected_router.post("/issues/{issue_id}/return", response_model=IssueOut)
def return_issue(
    issue_id: int,
    payload: IssueReturn,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    IssueService(session).return_part(
        issue_id=issue_id, returned_at=payload.returned_at, actor=current_user
    )
    returned = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    assert returned is not None
    return returned


@protected_router.patch("/issues/{issue_id}", response_model=IssueOut)
def update_issue(
    issue_id: int,
    payload: IssueUpdate,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    IssueService(session).update_issue_notes(
        issue_id=issue_id, notes=payload.notes, actor=current_user
    )
    updated = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    assert updated is not None
    return updated


@protected_router.delete("/issues/{issue_id}", status_code=204)
def delete_issue(
    issue_id: int,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    IssueService(session).delete_issue(issue_id=issue_id, actor=current_user)
    return Response(status_code=204)


# -- Адміністрування (лише admin; закрито на рівні роутера) --------------------


@admin_router.post("/parts", response_model=PartOut, status_code=201)
def create_part(
    payload: PartCreate, response: Response, session: Session = Depends(get_db)
) -> Part:
    _add_v1_deprecation_headers(response)
    part = Part(**payload.model_dump())
    try:
        return PartRepository(session).create(part)
    except IntegrityError as exc:
        raise DuplicateResourceError(
            "Порушено обмеження: sku має бути унікальним",
            resource="part",
            field="sku",
            value=payload.sku,
        ) from exc


@admin_router.patch("/parts/{part_id}", response_model=PartOut)
def update_part(
    part_id: int,
    payload: PartUpdate,
    response: Response,
    session: Session = Depends(get_db),
) -> Part:
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(part, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError(
            "Порушено обмеження цілісності даних", resource="part", resource_id=part_id
        ) from exc
    return part


@admin_router.delete("/parts/{part_id}", status_code=204)
def delete_part(
    part_id: int, response: Response, session: Session = Depends(get_db)
) -> Response:
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    try:
        PartRepository(session).delete(part)
    except IntegrityError as exc:
        raise ConflictError(
            "Деталь не можна видалити: на неї є видачі (RESTRICT)",
            resource="part",
            resource_id=part_id,
            reason="has_issues",
        ) from exc
    return Response(status_code=204)


@admin_router.post("/workshops", response_model=WorkshopOut, status_code=201)
def create_workshop(
    payload: WorkshopCreate, session: Session = Depends(get_db)
) -> Workshop:
    workshop = Workshop(**payload.model_dump())
    try:
        return WorkshopRepository(session).create(workshop)
    except IntegrityError as exc:
        raise DuplicateResourceError(
            "Порушено обмеження: code має бути унікальним",
            resource="workshop",
            field="code",
            value=payload.code,
        ) from exc


@admin_router.get("/users", response_model=list[AccountOut])
def list_users(
    role: Literal["user", "employee", "admin"] | None = Query(
        None, description="Фільтр за колонкою role"
    ),
    is_active: bool | None = Query(None, description="Фільтр за колонкою is_active"),
    search: str | None = Query(None, description="Підрядок у email або full_name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Account]:
    return AccountRepository(session).list(
        role=role, is_active=is_active, search=search, limit=limit, offset=offset
    )


@admin_router.post("/users", response_model=AccountOut, status_code=201)
def create_user(payload: AccountCreateRequest, session: Session = Depends(get_db)) -> Account:
    return AuthService(session).register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
    )


@admin_router.patch("/users/{user_id}", response_model=AccountOut)
def update_user(
    user_id: int,
    payload: AccountUpdateRequest,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Account:
    account = AccountRepository(session).get_by_id(user_id)
    if account is None:
        raise NotFoundError(resource="account", resource_id=user_id)
    changes = payload.model_dump(exclude_unset=True)
    if user_id == current_user.id and changes.get("is_active") is False:
        raise ValidationProblemError(
            errors=[
                FieldError(
                    field="is_active",
                    message="Не можна деактивувати власний акаунт",
                    code="cannot_deactivate_self",
                )
            ]
        )
    for field, value in changes.items():
        setattr(account, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError(
            "Порушено обмеження цілісності даних", resource="account", resource_id=user_id
        ) from exc
    return account


# -- Зведення (персонал) -------------------------------------------------------


@staff_router.get("/stats/summary", response_model=SummaryOut)
def summary(session: Session = Depends(get_db)) -> SummaryOut:
    return SummaryOut(
        parts_count=session.scalar(select(func.count()).select_from(Part)) or 0,
        workshops_count=session.scalar(select(func.count()).select_from(Workshop)) or 0,
        issues_count=session.scalar(select(func.count()).select_from(PartIssue)) or 0,
        open_issues_count=session.scalar(
            select(func.count()).select_from(PartIssue).where(PartIssue.returned_at.is_(None))
        )
        or 0,
        total_units_available=session.scalar(select(func.coalesce(func.sum(Part.quantity_available), 0)))
        or 0,
    )


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(protected_router)
app.include_router(staff_router)
