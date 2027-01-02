"""Репозиторій цехів-замовників. Фільтри — лише окремі колонки таблиці."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Workshop


class WorkshopRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, workshop_id: int) -> Workshop | None:
        return self._session.get(Workshop, workshop_id)

    def create(self, workshop: Workshop) -> Workshop:
        self._session.add(workshop)
        self._session.flush()
        return workshop

    def list(
        self,
        *,
        is_active: bool | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Workshop]:
        stmt = select(Workshop)
        if is_active is not None:
            stmt = stmt.where(Workshop.is_active.is_(is_active))
        if search:
            pattern = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Workshop.code.ilike(pattern),
                    Workshop.name.ilike(pattern),
                    Workshop.responsible_person.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Workshop.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt))
