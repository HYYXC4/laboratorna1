"""Лабораторна 6: одиниця виміру деталі ``parts.unit``.

Додає обов'язкову колонку ``unit`` до таблиці з рядками за тією самою
схемою, що й міграція 0002: nullable → CHECK → backfill → NOT NULL.
У v1 це сумісна зміна контракту (нове поле `unit` у відповіді деталі),
у v2 кількість і одиниця віддаються окремими полями `quantity`/`unit`.

Revision ID: 0004_part_unit
Revises: 0003_accounts_owner
Create Date: 2027-01-02

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_part_unit"
down_revision: Union[str, None] = "0003_accounts_owner"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UNIT_CHECK = "unit IN ('шт', 'кг', 'л', 'м', 'компл')"


def upgrade() -> None:
    with op.batch_alter_table("parts") as batch_op:
        batch_op.add_column(sa.Column("unit", sa.String(length=20), nullable=True))
        batch_op.create_check_constraint("ck_parts_unit_valid", _UNIT_CHECK)

    op.execute("UPDATE parts SET unit = 'шт' WHERE unit IS NULL")

    with op.batch_alter_table("parts") as batch_op:
        batch_op.alter_column(
            "unit",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default="шт",
        )


def downgrade() -> None:
    with op.batch_alter_table("parts") as batch_op:
        batch_op.drop_constraint("ck_parts_unit_valid", type_="check")
        batch_op.drop_column("unit")
