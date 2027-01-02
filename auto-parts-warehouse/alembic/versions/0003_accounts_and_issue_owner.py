"""Лабораторна 5: акаунти, відкликані токени та власник видачі.

Створює таблиці ``accounts`` (email + хеш пароля + роль) і
``revoked_tokens`` (JWT-ідентифікатори, відкликані logout/ротацією),
а також додає ``part_issues.owner_id`` — FK на акаунт-замовника.
Історичні видачі лишаються з ``owner_id IS NULL`` (їх бачить лише персонал);
усі нові видачі через API отримують власника.

Revision ID: 0003_accounts_owner
Revises: 0002_add_part_condition
Create Date: 2027-01-02

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_accounts_owner"
down_revision: Union[str, None] = "0002_add_part_condition"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "role IN ('user', 'employee', 'admin')", name="ck_accounts_role_valid"
        ),
        sa.UniqueConstraint("email", name="uq_accounts_email"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("token_type", sa.String(length=20), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "token_type IN ('access', 'refresh')", name="ck_revoked_tokens_type_valid"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["accounts.id"], name="fk_revoked_tokens_user_id", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("jti", name="uq_revoked_tokens_jti"),
        sa.PrimaryKeyConstraint("id"),
    )
    # Власник видачі (заявки). Batch потрібен для SQLite, нешкідливий для PG.
    with op.batch_alter_table("part_issues") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_part_issues_owner_id", "accounts", ["owner_id"], ["id"], ondelete="RESTRICT"
        )


def downgrade() -> None:
    with op.batch_alter_table("part_issues") as batch_op:
        batch_op.drop_constraint("fk_part_issues_owner_id", type_="foreignkey")
        batch_op.drop_column("owner_id")
    op.drop_table("revoked_tokens")
    op.drop_table("accounts")
