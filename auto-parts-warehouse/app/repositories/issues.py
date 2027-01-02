"""Репозиторій подій видачі.

Усі методи читання одразу підвантажують вкладені сутності
(``part`` і ``workshop``) через ``selectinload``. Саме це прибирає
проблему N+1: скільки б видач не повертав список, кількість SQL-запитів
стала (1 запит на видачі + 1 на деталі + 1 на цехи), а не лінійно зростає
від кількості рядків, як при лінивому завантаженні (див. scripts/demo_n1.py).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import PartIssue

# Статус видачі виводиться з колонки returned_at, а не зберігається окремо
# і вже точно не лежить ключем у JSONB.
OPEN = "open"
RETURNED = "returned"


class IssueRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _eager(stmt):
        return stmt.options(
            selectinload(PartIssue.part),
            selectinload(PartIssue.workshop),
        )

    def get_with_nested(self, issue_id: int) -> PartIssue | None:
        stmt = self._eager(select(PartIssue).where(PartIssue.id == issue_id))
        return self._session.scalar(stmt)

    def list(
        self,
        *,
        part_id: int | None = None,
        workshop_id: int | None = None,
        status: str | None = None,
        issued_from: datetime | None = None,
        issued_to: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[PartIssue]:
        stmt = self._eager(select(PartIssue))
        if part_id is not None:
            stmt = stmt.where(PartIssue.part_id == part_id)
        if workshop_id is not None:
            stmt = stmt.where(PartIssue.workshop_id == workshop_id)
        if status == OPEN:
            stmt = stmt.where(PartIssue.returned_at.is_(None))
        elif status == RETURNED:
            stmt = stmt.where(PartIssue.returned_at.is_not(None))
        if issued_from is not None:
            stmt = stmt.where(PartIssue.issued_at >= issued_from)
        if issued_to is not None:
            stmt = stmt.where(PartIssue.issued_at <= issued_to)
        stmt = stmt.order_by(PartIssue.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt))

    def list_open_by_part(self, part_id: int) -> list[PartIssue]:
        stmt = (
            self._eager(select(PartIssue))
            .where(PartIssue.part_id == part_id, PartIssue.returned_at.is_(None))
            .order_by(PartIssue.issued_at)
        )
        return list(self._session.scalars(stmt))
