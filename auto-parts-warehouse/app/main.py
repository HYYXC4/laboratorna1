"""HTTP API складу автозапчастин (FastAPI).

Межі шарів:

* ``app/repositories/*`` — тільки SQL-запити (фільтри, жадібне завантаження);
* ``app/services.py`` — бізнес-операції (атомарне списання/повернення);
* ``app/db.py:get_db`` — межа транзакції як залежність: коміт на успіху,
  відкат на винятку, репозиторії/сервіс самі нічого не коммітять.

Усі query-параметри фільтрів відповідають окремим колонкам таблиць.
Фільтра за ключами JSONB-колонки ``parts.attributes`` не існує навмисно.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Part, PartIssue, Workshop
from app.repositories import IssueRepository, PartRepository, WorkshopRepository
from app.schemas import (
    IssueCreate,
    IssueOut,
    IssueReturn,
    PartCreate,
    PartOut,
    SummaryOut,
    WorkshopCreate,
    WorkshopOut,
)
from app.services import (
    AlreadyReturnedError,
    InsufficientStockError,
    IssueService,
    NotFoundError,
)

app = FastAPI(title="Склад автозапчастин", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# -- Деталі -----------------------------------------------------------------


@app.get("/parts", response_model=list[PartOut])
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


@app.post("/parts", response_model=PartOut, status_code=201)
def create_part(payload: PartCreate, session: Session = Depends(get_db)) -> Part:
    part = Part(**payload.model_dump())
    try:
        return PartRepository(session).create(part)
    except IntegrityError as exc:
        raise HTTPException(409, "Порушено обмеження: sku має бути унікальним") from exc


@app.get("/parts/{part_id}", response_model=PartOut)
def get_part(part_id: int, session: Session = Depends(get_db)) -> Part:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise HTTPException(404, f"деталь id={part_id} не знайдено")
    return part


# -- Цехи -------------------------------------------------------------------


@app.get("/workshops", response_model=list[WorkshopOut])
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


@app.post("/workshops", response_model=WorkshopOut, status_code=201)
def create_workshop(payload: WorkshopCreate, session: Session = Depends(get_db)) -> Workshop:
    workshop = Workshop(**payload.model_dump())
    try:
        return WorkshopRepository(session).create(workshop)
    except IntegrityError as exc:
        raise HTTPException(409, "Порушено обмеження: code має бути унікальним") from exc


@app.get("/workshops/{workshop_id}", response_model=WorkshopOut)
def get_workshop(workshop_id: int, session: Session = Depends(get_db)) -> Workshop:
    workshop = WorkshopRepository(session).get_by_id(workshop_id)
    if workshop is None:
        raise HTTPException(404, f"цех id={workshop_id} не знайдено")
    return workshop


# -- Видачі -----------------------------------------------------------------


@app.get("/issues", response_model=list[IssueOut])
def list_issues(
    part_id: int | None = Query(None, description="Фільтр за колонкою part_id"),
    workshop_id: int | None = Query(None, description="Фільтр за колонкою workshop_id"),
    status: Literal["open", "returned"] | None = Query(
        None, description="open — returned_at IS NULL; returned — returned_at IS NOT NULL"
    ),
    issued_from: datetime | None = Query(None, description="issued_at >= issued_from"),
    issued_to: datetime | None = Query(None, description="issued_at <= issued_to"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[PartIssue]:
    # Репозиторій жадібно підвантажує part і workshop (selectinload):
    # список із вкладеними сутностями виконується сталою кількістю запитів.
    return IssueRepository(session).list(
        part_id=part_id,
        workshop_id=workshop_id,
        status=status,
        issued_from=issued_from,
        issued_to=issued_to,
        limit=limit,
        offset=offset,
    )


@app.post("/issues", response_model=IssueOut, status_code=201)
def create_issue(payload: IssueCreate, session: Session = Depends(get_db)) -> PartIssue:
    service = IssueService(session)
    try:
        issue = service.issue_part(
            part_id=payload.part_id,
            workshop_id=payload.workshop_id,
            quantity=payload.quantity,
            issued_at=payload.issued_at,
        )
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InsufficientStockError as exc:
        raise HTTPException(409, str(exc)) from exc
    # Підвантажуємо вкладені сутності тим самим запитом репозиторію,
    # щоб відповідь містила деталь і цех без додаткових лінивих запитів.
    created = IssueRepository(session).get_with_nested(issue.id)
    assert created is not None
    return created


@app.post("/issues/{issue_id}/return", response_model=IssueOut)
def return_issue(
    issue_id: int, payload: IssueReturn, session: Session = Depends(get_db)
) -> PartIssue:
    service = IssueService(session)
    try:
        service.return_part(issue_id=issue_id, returned_at=payload.returned_at)
    except NotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AlreadyReturnedError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    returned = IssueRepository(session).get_with_nested(issue_id)
    assert returned is not None
    return returned


# -- Зведення ---------------------------------------------------------------


@app.get("/stats/summary", response_model=SummaryOut)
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
