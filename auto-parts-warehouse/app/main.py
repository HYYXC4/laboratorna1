"""HTTP API складу автозапчастин (FastAPI), лабораторні 4–5.

Межі шарів:

* ``app/repositories/*`` — тільки SQL-запити (фільтри, жадібне завантаження,
  а для видач — умова власника в самому запиті);
* ``app/services.py`` — бізнес-операції (атомарне списання/повернення,
  акаунти, токени);
* ``app/db.py:get_db`` — межа транзакції як залежність;
* ``app/deps.py`` — ланцюг залежностей доступу: claims → user → роль.

Маршрути (лабораторна 5):
публічні — лише ``/auth/register``, ``/auth/login``, ``/auth/refresh``;
усі робочі маршрути закриті залежністю ``get_current_user`` на рівні роутера;
група ``/admin`` закрита на рівні роутера залежністю ``require_role("admin")``
(номенклатура складається там); зведення — для персоналу.

Усі query-параметри фільтрів відповідають окремим колонкам таблиць.
Фільтра за ключами JSONB-колонки ``parts.attributes`` не існує навмисно.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_claims, get_current_user, require_role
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
    RefreshRequest,
    RegisterRequest,
    SummaryOut,
    TokenPairOut,
    WorkshopCreate,
    WorkshopOut,
)
from app.services import (
    AlreadyReturnedError,
    AuthService,
    AuthTokenError,
    EmailAlreadyRegisteredError,
    InsufficientStockError,
    InvalidCredentialsError,
    IssueService,
    NotFoundError,
)

app = FastAPI(title="Склад автозапчастин", version="2.0.0")

auth_router = APIRouter(prefix="/auth", tags=["Аутентифікація"])
# Усі робочі маршрути — лише для автентифікованих (ланцюг залежностей).
protected_router = APIRouter(dependencies=[Depends(get_current_user)], tags=["Дані складу"])
# Група /admin закривається на рівні роутера: далі лише адміністратор.
admin_router = APIRouter(
    prefix="/admin",
    tags=["Адміністрування"],
    dependencies=[Depends(require_role("admin"))],
)
# Зведення бачить лише персонал (комірник і адміністратор).
staff_router = APIRouter(
    tags=["Зведення"], dependencies=[Depends(require_role(ROLE_EMPLOYEE, "admin"))]
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# -- Аутентифікація ----------------------------------------------------------


@auth_router.post("/register", response_model=AccountOut, status_code=201)
def register(payload: RegisterRequest, session: Session = Depends(get_db)) -> Account:
    """Публічна реєстрація: роль завжди `user` (замовник), пароль хешується."""
    try:
        return AuthService(session).register(
            email=payload.email, password=payload.password, full_name=payload.full_name
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(409, str(exc)) from exc


@auth_router.post("/login", response_model=TokenPairOut)
def login(payload: LoginRequest, session: Session = Depends(get_db)) -> dict:
    try:
        return AuthService(session).login(email=payload.email, password=payload.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            401, str(exc), headers={"WWW-Authenticate": "Bearer"}
        ) from exc


@auth_router.post("/refresh", response_model=TokenPairOut)
def refresh(payload: RefreshRequest, session: Session = Depends(get_db)) -> dict:
    try:
        return AuthService(session).refresh(refresh_token=payload.refresh_token)
    except AuthTokenError as exc:
        raise HTTPException(
            401, str(exc), headers={"WWW-Authenticate": "Bearer"}
        ) from exc


@auth_router.post("/logout", status_code=204)
def logout(
    payload: LogoutRequest | None = Body(default=None),
    claims: dict[str, Any] = Depends(get_current_claims),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    try:
        AuthService(session).logout(
            user=current_user,
            access_claims=claims,
            refresh_token=payload.refresh_token if payload else None,
        )
    except AuthTokenError as exc:
        raise HTTPException(
            401, str(exc), headers={"WWW-Authenticate": "Bearer"}
        ) from exc
    return Response(status_code=204)


@auth_router.get("/me", response_model=AccountOut)
def me(current_user: Account = Depends(get_current_user)) -> Account:
    return current_user


# -- Деталі (номенклатура): читання — усім автентифікованим --------------------


@protected_router.get("/parts", response_model=list[PartOut])
def list_parts(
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
def get_part(part_id: int, session: Session = Depends(get_db)) -> Part:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise HTTPException(404, f"деталь id={part_id} не знайдено")
    return part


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
        raise HTTPException(404, f"цех id={workshop_id} не знайдено")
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
    # Репозиторій для ролі user накладає AND owner_id = current_user.id
    # безпосередньо в SQL; комірник/адмін бачать усі заявки.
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
        raise HTTPException(404, f"видача id={issue_id} не знайдена")
    return issue


@protected_router.post("/issues", response_model=IssueOut, status_code=201)
def create_issue(
    payload: IssueCreate,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    service = IssueService(session)
    try:
        issue = service.issue_part(
            part_id=payload.part_id,
            workshop_id=payload.workshop_id,
            quantity=payload.quantity,
            issued_at=payload.issued_at,
            owner_id=payload.owner_id,
            actor=current_user,
        )
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InsufficientStockError as exc:
        raise HTTPException(409, str(exc)) from exc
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
    service = IssueService(session)
    try:
        service.return_part(
            issue_id=issue_id, returned_at=payload.returned_at, actor=current_user
        )
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AlreadyReturnedError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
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
    service = IssueService(session)
    try:
        service.update_issue_notes(
            issue_id=issue_id, notes=payload.notes, actor=current_user
        )
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    updated = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    assert updated is not None
    return updated


@protected_router.delete("/issues/{issue_id}", status_code=204)
def delete_issue(
    issue_id: int,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    service = IssueService(session)
    try:
        service.delete_issue(issue_id=issue_id, actor=current_user)
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return Response(status_code=204)


# -- Адміністрування (лише admin; закрито на рівні роутера) --------------------


@admin_router.post("/parts", response_model=PartOut, status_code=201)
def create_part(payload: PartCreate, session: Session = Depends(get_db)) -> Part:
    """Редагування номенклатури — лише адміністратор."""
    part = Part(**payload.model_dump())
    try:
        return PartRepository(session).create(part)
    except IntegrityError as exc:
        raise HTTPException(409, "Порушено обмеження: sku має бути унікальним") from exc


@admin_router.patch("/parts/{part_id}", response_model=PartOut)
def update_part(
    part_id: int, payload: PartUpdate, session: Session = Depends(get_db)
) -> Part:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise HTTPException(404, f"деталь id={part_id} не знайдено")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(part, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "Порушено обмеження цілісності даних") from exc
    return part


@admin_router.delete("/parts/{part_id}", status_code=204)
def delete_part(part_id: int, session: Session = Depends(get_db)) -> Response:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise HTTPException(404, f"деталь id={part_id} не знайдено")
    try:
        PartRepository(session).delete(part)
    except IntegrityError as exc:
        raise HTTPException(
            409, "Деталь не можна видалити: на неї є видачі (RESTRICT)"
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
        raise HTTPException(409, "Порушено обмеження: code має бути унікальним") from exc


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
    """Адміністратор може створити акаунт із будь-якою роллю."""
    try:
        return AuthService(session).register(
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            role=payload.role,
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(409, str(exc)) from exc


@admin_router.patch("/users/{user_id}", response_model=AccountOut)
def update_user(
    user_id: int,
    payload: AccountUpdateRequest,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Account:
    account = AccountRepository(session).get_by_id(user_id)
    if account is None:
        raise HTTPException(404, f"акаунт id={user_id} не знайдено")
    changes = payload.model_dump(exclude_unset=True)
    if user_id == current_user.id and changes.get("is_active") is False:
        raise HTTPException(422, "Не можна деактивувати власний акаунт")
    for field, value in changes.items():
        setattr(account, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "Порушено обмеження цілісності даних") from exc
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
