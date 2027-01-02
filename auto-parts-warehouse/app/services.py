"""Сервісний шар: бізнес-операції над лічильником доступних одиниць.

Головна точка лабораторної — відтворення і виправлення гонки на лічильнику
``parts.quantity_available``.

Наївна реалізація (антипатерн, див. scripts/demo_race.py) виглядає так::

    part = session.get(Part, part_id)
    if part.quantity_available >= quantity:      # прочитали
        time.sleep(...)                           # <-- сюди вклинюється гонка
        part.quantity_available -= quantity       # записали «наосліп»

Два паралельні запити читають одне й те саме значення, обидва вважають,
що запас є, і обидва списують — кількість перевидає наявну (oversell).

Правильна реалізація нижче не читає лічильник у Python взагалі. Списання
виконується одним атомарним UPDATE з умовою в самому стейтменті::

    UPDATE parts
       SET quantity_available = quantity_available - :qty
     WHERE id = :id AND quantity_available >= :qty

БД блокує рядок на час оновлення і повторно перевіряє умову для кожного
виконувача; рівно один конкурент отримає rowcount == 1, решта — 0, і ми
повертаємо 409 Conflict. Це працює і під паралельними транзакціями різних
процесів, на відміну від ``SELECT ... FOR UPDATE`` така форма не залежить
від ізоляції читання і не провокує дедлоків на двох сусідніх лічильниках.

Повернення симетричне: спочатку атомарно «займаємо» видачу переведенням
``returned_at`` з NULL у значення (двічі повернути одну видачу не можна),
і лише тоді тим самим рядком транзакції збільшуємо лічильник деталі.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Part, PartIssue, Workshop


class NotFoundError(Exception):
    """Сутність за вказаним id не існує."""


class InsufficientStockError(Exception):
    """На складі менше одиниць, ніж запитується у видачі."""


class AlreadyReturnedError(Exception):
    """Видача вже завершена поверненням."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class IssueService:
    """Операції видачі/повернення. Транзакцію не комітить — це робить
    залежність ``get_db`` (межа транзакції) або ``session_scope``."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def issue_part(
        self,
        *,
        part_id: int,
        workshop_id: int,
        quantity: int,
        issued_at: datetime | None = None,
    ) -> PartIssue:
        if quantity <= 0:
            raise ValueError("quantity має бути більшою за нуль")

        # Перевірки існування — не читання лічильника, гонки тут немає.
        if self._session.scalar(select(Workshop.id).where(Workshop.id == workshop_id)) is None:
            raise NotFoundError(f"цех id={workshop_id} не знайдено")
        if self._session.scalar(select(Part.id).where(Part.id == part_id)) is None:
            raise NotFoundError(f"деталь id={part_id} не знайдено")

        # Атомарне списання: умова «вистачає запасу» перевіряється БД
        # у тому самому стейтменті, що й списання, — гонці немає де вклинитись.
        result = self._session.execute(
            update(Part)
            .where(Part.id == part_id, Part.quantity_available >= quantity)
            .values(quantity_available=Part.quantity_available - quantity)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise InsufficientStockError(
                f"недостатньо одиниць деталі id={part_id}: запитується {quantity}"
            )

        issue = PartIssue(
            part_id=part_id,
            workshop_id=workshop_id,
            quantity=quantity,
            issued_at=issued_at or _utcnow(),
        )
        self._session.add(issue)
        self._session.flush()
        return issue

    def return_part(
        self, *, issue_id: int, returned_at: datetime | None = None
    ) -> PartIssue:
        returned_at = returned_at or _utcnow()

        row = self._session.execute(
            select(PartIssue.part_id, PartIssue.quantity, PartIssue.issued_at, PartIssue.returned_at)
            .where(PartIssue.id == issue_id)
        ).first()
        if row is None:
            raise NotFoundError(f"видача id={issue_id} не знайдена")
        part_id, quantity, issued_at, existing_returned_at = row
        if existing_returned_at is not None:
            raise AlreadyReturnedError(f"видача id={issue_id} вже повернена")
        if returned_at.replace(tzinfo=None) < issued_at.replace(tzinfo=None):
            raise ValueError("returned_at не може бути раніше за issued_at")

        # Атомарно переводимо видачу в стан «повернуто»: WHERE returned_at IS NULL
        # гарантує, що два паралельні повернення однієї видачі не нарахують
        # запас двічі.
        result = self._session.execute(
            update(PartIssue)
            .where(PartIssue.id == issue_id, PartIssue.returned_at.is_(None))
            .values(returned_at=returned_at)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise AlreadyReturnedError(f"видача id={issue_id} вже повернена")

        self._session.execute(
            update(Part)
            .where(Part.id == part_id)
            .values(quantity_available=Part.quantity_available + quantity)
            .execution_options(synchronize_session=False)
        )
        self._session.flush()
        issue = self._session.get(PartIssue, issue_id)
        assert issue is not None  # щойно оновили цей рядок у тій самій транзакції
        return issue
