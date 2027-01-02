"""Репозиторій подій видачі (заявок на деталі).

Лабораторна 5: перевірка власника виконується **умовою в самому SQL-запиті**.
Якщо актор — замовник (роль ``user``), кожен запит автоматично отримує
``AND part_issues.owner_id = :current_user_id``; чужий об'єкт при цьому
не існує з точки зору запиту (API повертає 404, а не 403, і не розкриває
існування чужої заявки). Комірник (``employee``) і адміністратор
(``admin``) бачать усі видачі. ``actor=None`` — довірений внутрішній виклик
(скрипти/тести репозиторію), доступ без обмеження власника.

Усі методи читання одразу підвантажують ``part`` і ``workshop`` через
``selectinload`` (анти-N+1 з лабораторної 4).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import ROLE_USER, Account, PartIssue

# Статус видачі виводиться з колонки returned_at, а не зберігається окремо
# і вже точно не лежить ключем у JSONB.
OPEN = "open"
RETURNED = "returned"


def with_owner_scope(stmt, actor: Account | None):
    """Накладає умову власника на будь-який стейтмент (SELECT/UPDATE/DELETE)."""
    if actor is not None and actor.role == ROLE_USER:
        return stmt.where(PartIssue.owner_id == actor.id)
    return stmt


class IssueRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _eager(stmt):
        return stmt.options(
            selectinload(PartIssue.part),
            selectinload(PartIssue.workshop),
        )

    def get_with_nested(
        self, issue_id: int, *, actor: Account | None = None
    ) -> PartIssue | None:
        stmt = self._eager(select(PartIssue).where(PartIssue.id == issue_id))
        stmt = with_owner_scope(stmt, actor)
        return self._session.scalar(stmt)

    def list(
        self,
        *,
        actor: Account | None = None,
        part_id: int | None = None,
        workshop_id: int | None = None,
        owner_id: int | None = None,
        status: str | None = None,
        issued_from: datetime | None = None,
        issued_to: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[PartIssue]:
        stmt = self._eager(select(PartIssue))
        # Власник для замовника підмішується в запит автоматично і має
        # пріоритет над явним owner_id: чужих заявок у вибірці не буде.
        stmt = with_owner_scope(stmt, actor)
        if part_id is not None:
            stmt = stmt.where(PartIssue.part_id == part_id)
        if workshop_id is not None:
            stmt = stmt.where(PartIssue.workshop_id == workshop_id)
        if owner_id is not None:
            stmt = stmt.where(PartIssue.owner_id == owner_id)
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
