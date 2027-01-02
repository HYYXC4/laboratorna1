"""Ланцюг залежностей доступу (лабораторні 5–6).

``get_current_claims``  — розшифровує access-токен і перевіряє, чи не
                           відкликаний він (logout/ротація);
``get_current_user``    — поверх claims завантажує акаунт і перевіряє активність;
``require_role(...)``   — фабрика залежності для рольових маршрутів.

Помилки тут — доменні винятки лабораторної 6 (`UnauthorizedError`/`ForbiddenError`),
їхній єдиний формат Problem збирає зареєстрований обробник.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ForbiddenError, UnauthorizedError
from app.models import Account
from app.repositories.accounts import AccountRepository
from app.security import InvalidTokenError, decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_claims(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        claims = decode_token(token, expected_type="access")
    except InvalidTokenError as exc:
        raise UnauthorizedError("Невалідний або прострочений токен") from exc
    if AccountRepository(session).is_token_revoked(claims["jti"]):
        raise UnauthorizedError("Токен відкликано (logout)")
    return claims


def get_current_user(
    claims: dict[str, Any] = Depends(get_current_claims),
    session: Session = Depends(get_db),
) -> Account:
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Невалідний або прострочений токен") from exc
    user = AccountRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Обліковий запис не існує або неактивний")
    return user


def require_role(*roles: str):
    """Залежність-фабрика: пропускає лише вказані ролі, інакше 403 Problem."""

    def dependency(current_user: Account = Depends(get_current_user)) -> Account:
        if current_user.role not in roles:
            raise ForbiddenError(
                "Доступ заборонено для цієї ролі",
                required_roles=list(roles),
                actual_role=current_user.role,
            )
        return current_user

    return dependency
