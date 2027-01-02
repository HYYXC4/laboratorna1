"""Моделі даних складу автозапчастин (SQLAlchemy 2.0).

Три сутності предметної області:

``Part``       — каталожна позиція (деталь) з числовим лічильником доступних
                 одиниць ``quantity_available``;
``Workshop``   — цех-замовник, який отримує деталі;
``PartIssue``  — подія видачі: дата видачі ``issued_at`` та необов'язкова
                 дата завершення (повернення) ``returned_at``.

Правила з базової умови, реалізовані тут:

* усі обмеження (UNIQUE / CHECK / FOREIGN KEY) мають імена ``uq_*`` / ``ck_*``
  / ``fk_*`` — їх видно і в БД, і в міграціях;
* рівно один складений індекс — ``ix_part_issues_part_id_issued_at``
  на ``part_issues(part_id, issued_at)``: прискорює типові запити
  «історія видач деталі за період» / «останні видачі деталі»;
* рівно одна колонка JSONB — ``parts.attributes`` для довільних налаштувань
  (вага, OEM-кросси, постачальник…); жоден фільтр API не звертається до
  ключів цієї колонки — усі фільтри відповідають окремим колонкам.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# JSONB у PostgreSQL; на SQLite (локальні тести) той самий тип компілюється
# у звичайний JSON, тож моделі й міграції однаково працюють на обох БД.
JSONBType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

#: Допустимі стани деталі. Колонка ``condition`` додана другою міграцією
#: як обов'язкова (NOT NULL) — див. alembic/versions/0002_*.
PART_CONDITIONS = ("new", "used", "refurbished")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Part(Base):
    """Каталожна позиція складу: деталь із залишком на складі."""

    __tablename__ = "parts"
    __table_args__ = (
        sa.UniqueConstraint("sku", name="uq_parts_sku"),
        sa.CheckConstraint(
            "quantity_available >= 0",
            name="ck_parts_quantity_available_non_negative",
        ),
        sa.CheckConstraint(
            "condition IN ('new', 'used', 'refurbished')",
            name="ck_parts_condition_valid",
        ),
        sa.CheckConstraint(
            "minimum_stock >= 0",
            name="ck_parts_minimum_stock_non_negative",
        ),
        sa.CheckConstraint(
            "unit_price IS NULL OR unit_price >= 0",
            name="ck_parts_unit_price_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    manufacturer: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    # Обов'язкова колонка, додана міграцією 0002 до таблиці з рядками.
    condition: Mapped[str] = mapped_column(
        sa.String(20), nullable=False, default="new", server_default="new"
    )
    quantity_available: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default="0"
    )
    minimum_stock: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default="0"
    )
    unit_price: Mapped[Decimal | None] = mapped_column(sa.Numeric(10, 2), nullable=True)
    # Єдина JSONB-колонка проєкту: довільні атрибути конкретної деталі.
    # Фільтри API її НЕ використовують (див. REPORT.md, таблиця фільтрів).
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, nullable=False, default=dict, server_default=sa.text("'{}'")
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=_utcnow, server_default=sa.func.now()
    )

    issues: Mapped[list[PartIssue]] = relationship(back_populates="part")


class Workshop(Base):
    """Цех-замовник, який отримує деталі зі складу."""

    __tablename__ = "workshops"
    __table_args__ = (
        sa.UniqueConstraint("code", name="uq_workshops_code"),
        sa.CheckConstraint("length(code) >= 2", name="ck_workshops_code_min_length"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    responsible_person: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=_utcnow, server_default=sa.func.now()
    )

    issues: Mapped[list[PartIssue]] = relationship(back_populates="workshop")


class PartIssue(Base):
    """Подія видачі деталі цеху; ``returned_at IS NULL`` — ще не повернуто."""

    __tablename__ = "part_issues"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["part_id"], ["parts.id"], name="fk_part_issues_part_id", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["workshop_id"],
            ["workshops.id"],
            name="fk_part_issues_workshop_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_part_issues_quantity_positive"),
        sa.CheckConstraint(
            "returned_at IS NULL OR returned_at >= issued_at",
            name="ck_part_issues_return_after_issue",
        ),
        # Єдиний складений індекс проєкту.
        sa.Index("ix_part_issues_part_id_issued_at", "part_id", "issued_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    workshop_id: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=_utcnow, server_default=sa.func.now()
    )
    # Необов'язкова дата завершення події (повернення деталі на склад).
    returned_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    part: Mapped[Part] = relationship(back_populates="issues")
    workshop: Mapped[Workshop] = relationship(back_populates="issues")

    @property
    def is_open(self) -> bool:
        """Видача ще не завершена поверненням."""
        return self.returned_at is None
