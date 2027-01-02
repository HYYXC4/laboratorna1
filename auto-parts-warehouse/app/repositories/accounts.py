"""Репозиторій акаунтів і відкликаних токенів (лабораторна 5)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Account, RevokedToken


class AccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, account_id: int) -> Account | None:
        return self._session.get(Account, account_id)

    def get_by_email(self, email: str) -> Account | None:
        return self._session.scalar(select(Account).where(Account.email == email))

    def create(self, account: Account) -> Account:
        self._session.add(account)
        self._session.flush()
        return account

    def list(
        self,
        *,
        role: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Account]:
        """Фільтри — окремі колонки таблиці accounts (email, full_name, role, is_active)."""
        stmt = select(Account)
        if role is not None:
            stmt = stmt.where(Account.role == role)
        if is_active is not None:
            stmt = stmt.where(Account.is_active.is_(is_active))
        if search:
            pattern = f"%{search}%"
            stmt = stmt.where(
                or_(Account.email.ilike(pattern), Account.full_name.ilike(pattern))
            )
        stmt = stmt.order_by(Account.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt))

    # --- Відкликані токени (logout / ротація refresh) ---

    def is_token_revoked(self, jti: str) -> bool:
        exists = self._session.scalar(
            select(RevokedToken.id).where(RevokedToken.jti == jti)
        )
        return exists is not None

    def revoke_token(
        self, *, jti: str, token_type: str, user_id: int, expires_at: datetime
    ) -> None:
        if self.is_token_revoked(jti):
            return
        self._session.add(
            RevokedToken(
                jti=jti,
                token_type=token_type,
                user_id=user_id,
                expires_at=expires_at,
            )
        )
        self._session.flush()
