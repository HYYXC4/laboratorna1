"""Ланцюг залежностей доступу (лабораторна 5).

``get_current_claims``  — розшифровує access-токен і перевіряє, чи не
                           відкликаний він (logout/ротація);
``get_current_user``    — поверх claims завантажує акаунт і перевіряє активність;
``require_role(...)``   — фабрика залежності для рольових маршрутів.

Роутери вішають ці залежності групами: усі робочі маршрути вимагають
автентифікованого користувача, група ``/admin`` на рівні роутера вимагає
роль ``admin``, а зведення — роль ``employee`` або ``admin``. Публічні
лишаються лише реєстрація, вхід і оновлення токена.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Account
from app.repositories.accounts import AccountRepository
from app.security import InvalidTokenError, decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _unauthorized(detail: str = "Невалідний або прострочений токен") -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_claims(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        claims = decode_token(token, expected_type="access")
    except InvalidTokenError as exc:
        raise _unauthorized() from exc
    if AccountRepository(session).is_token_revoked(claims["jti"]):
        raise _unauthorized("Токен відкликано (logout)")
    return claims


def get_current_user(
    claims: dict[str, Any] = Depends(get_current_claims),
    session: Session = Depends(get_db),
) -> Account:
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise _unauthorized() from exc
    user = AccountRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Обліковий запис не існує або неактивний")
    return user


def require_role(*roles: str):
    """Залежність-фабрика: пропускає лише вказані ролі, інакше 403."""

    def dependency(current_user: Account = Depends(get_current_user)) -> Account:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=403,
                detail=f"Доступ лише для ролей: {', '.join(roles)}",
            )
        return current_user

    return dependency
