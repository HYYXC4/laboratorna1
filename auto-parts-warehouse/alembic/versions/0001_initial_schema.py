"""Початкова схема: parts, workshops, part_issues.

Створює три таблиці з іменованими обмеженнями, єдиним складеним індексом
``ix_part_issues_part_id_issued_at`` та JSONB-колонкою ``parts.attributes``.
Колонки ``parts.condition`` тут ще немає — її додає міграція 0002.

Revision ID: 0001_initial
Revises:
Create Date: 2027-01-02

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# JSONB у PostgreSQL; JSON — запасний варіант для SQLite (локальні тести).
_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "parts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("manufacturer", sa.String(length=150), nullable=False),
        sa.Column("quantity_available", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("minimum_stock", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unit_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("attributes", _JSONB, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "quantity_available >= 0", name="ck_parts_quantity_available_non_negative"
        ),
        sa.CheckConstraint(
            "minimum_stock >= 0", name="ck_parts_minimum_stock_non_negative"
        ),
        sa.CheckConstraint(
            "unit_price IS NULL OR unit_price >= 0", name="ck_parts_unit_price_non_negative"
        ),
        sa.UniqueConstraint("sku", name="uq_parts_sku"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "workshops",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("responsible_person", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(code) >= 2", name="ck_workshops_code_min_length"),
        sa.UniqueConstraint("code", name="uq_workshops_code"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "part_issues",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("part_id", sa.Integer(), nullable=False),
        sa.Column("workshop_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("returned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("quantity > 0", name="ck_part_issues_quantity_positive"),
        sa.CheckConstraint(
            "returned_at IS NULL OR returned_at >= issued_at",
            name="ck_part_issues_return_after_issue",
        ),
        sa.ForeignKeyConstraint(
            ["part_id"], ["parts.id"], name="fk_part_issues_part_id", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["workshop_id"],
            ["workshops.id"],
            name="fk_part_issues_workshop_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Єдиний складений індекс проєкту: прискорює запити історії видач
    # конкретної деталі («видачі деталі X за період», сторінкування історії).
    op.create_index(
        "ix_part_issues_part_id_issued_at",
        "part_issues",
        ["part_id", "issued_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_part_issues_part_id_issued_at", table_name="part_issues")
    op.drop_table("part_issues")
    op.drop_table("workshops")
    op.drop_table("parts")
