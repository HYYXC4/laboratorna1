"""Репозиторій каталожних позицій (деталей).

Кожен параметр фільтра відповідає окремій колонці таблиці ``parts``.
Фільтрів за ключами JSONB-колонки ``attributes`` тут свідомо немає.
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Part


class PartRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, part_id: int) -> Part | None:
        return self._session.get(Part, part_id)

    def get_by_sku(self, sku: str) -> Part | None:
        return self._session.scalar(select(Part).where(Part.sku == sku))

    def create(self, part: Part) -> Part:
        self._session.add(part)
        self._session.flush()  # перевірка UNIQUE/CHECK відбудеться тут, не на коміті
        return part

    def delete(self, part: Part) -> None:
        self._session.delete(part)
        self._session.flush()

    def list(
        self,
        *,
        category: str | None = None,
        manufacturer: str | None = None,
        condition: str | None = None,
        min_quantity: int | None = None,
        max_quantity: int | None = None,
        low_stock_only: bool = False,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Part]:
        stmt = select(Part)
        if category is not None:
            stmt = stmt.where(Part.category == category)
        if manufacturer is not None:
            stmt = stmt.where(Part.manufacturer == manufacturer)
        if condition is not None:
            stmt = stmt.where(Part.condition == condition)
        if min_quantity is not None:
            stmt = stmt.where(Part.quantity_available >= min_quantity)
        if max_quantity is not None:
            stmt = stmt.where(Part.quantity_available <= max_quantity)
        if low_stock_only:
            # Поріг запасу — окрема колонка minimum_stock, а не ключ у JSONB.
            stmt = stmt.where(Part.quantity_available <= Part.minimum_stock)
        if search:
            pattern = f"%{search}%"
            stmt = stmt.where(or_(Part.sku.ilike(pattern), Part.name.ilike(pattern)))
        stmt = stmt.order_by(Part.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt))
