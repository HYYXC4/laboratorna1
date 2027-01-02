"""Додає обов'язкову колонку ``parts.condition`` до таблиці з рядками.

Проблема: ``ADD COLUMN ... NOT NULL`` без значення за замовчуванням на
непорожній таблиці неможлива (PostgreSQL відхилить міграцію, а «NOT NULL
зі значенням за замовчуванням для кожного рядка» приховує витрати на
переписування таблиці). Коректний порядок, використаний тут:

1. додати колонку як nullable;
2. додати іменоване CHECK-обмеження (NULL умову ``x IN (...)`` не порушує);
3. заповнити значенням за замовчуванням усі наявні рядки (backfill);
4. зробити колонку NOT NULL і задати серверне значення за замовчуванням.

На кроці 3 жоден рядок не лишається без значення, тому крок 4 проходить
на будь-якому обсязі наявних даних.

Revision ID: 0002_add_part_condition
Revises: 0001_initial
Create Date: 2027-01-02

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_part_condition"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CONDITION_CHECK = "condition IN ('new', 'used', 'refurbished')"


def upgrade() -> None:
    # 1–2. Nullable-колонка + іменоване обмеження.
    # batch_alter_table потрібен для SQLite (немає ALTER COLUMN) і нешкідливий
    # для PostgreSQL, де операції виконуються звичайними ALTER.
    with op.batch_alter_table("parts") as batch_op:
        batch_op.add_column(sa.Column("condition", sa.String(length=20), nullable=True))
        batch_op.create_check_constraint("ck_parts_condition_valid", _CONDITION_CHECK)

    # 3. Backfill наявних рядків.
    op.execute("UPDATE parts SET condition = 'new' WHERE condition IS NULL")

    # 4. Тепер колонку можна зробити обов'язковою.
    with op.batch_alter_table("parts") as batch_op:
        batch_op.alter_column(
            "condition",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default="new",
        )


def downgrade() -> None:
    with op.batch_alter_table("parts") as batch_op:
        batch_op.drop_constraint("ck_parts_condition_valid", type_="check")
        batch_op.drop_column("condition")
