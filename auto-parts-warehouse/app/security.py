"""Паролі та JWT-токени (лабораторна 5).

Паролі ніколи не зберігаються у відкритому вигляді: використовується
PBKDF2-HMAC-SHA256 із випадковою сіллю (16 байт) і 600 000 ітерацій —
алгоритм зі стандартної бібліотеки, тож на Windows не потрібні жодні
компілятори (на відміну від bcrypt/passlib з їхніми нативними збірками).

Токени — JWT (HS256, бібліотека PyJWT):
``access`` живе 30 хвилин (за замовчуванням), ``refresh`` — 7 днів.
Кожен токен містить ``sub`` (id акаунта), ``email``, ``role``, ``type``,
``jti`` (унікальний ідентифікатор, за яким токен можна відкликати) та ``exp``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.config import (
    get_access_token_expire_minutes,
    get_auth_secret_key,
    get_refresh_token_expire_days,
)

_ALGORITHM = "HS256"
_PBKDF2_ITERATIONS = 600_000
_HASH_PREFIX = "pbkdf2_sha256"


class InvalidTokenError(Exception):
    """Токен відсутній, підпис недійсний, тип не той або строк вийшов."""


# --- Паролі ------------------------------------------------------------------


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS, dklen=32
    )
    return "$".join(
        [
            _HASH_PREFIX,
            str(_PBKDF2_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        ]
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        prefix, iterations_raw, salt_b64, digest_b64 = stored_hash.split("$", 3)
        if prefix != _HASH_PREFIX:
            return False
        iterations = int(iterations_raw)
        salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
    except Exception:
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations, dklen=len(expected)
    )
    return hmac.compare_digest(candidate, expected)


# --- Токени ------------------------------------------------------------------


def _issue_token(user: Any, token_type: str, lifetime: timedelta) -> tuple[str, dict[str, Any]]:
    now = datetime.now(timezone.utc)
    expires_at = now + lifetime
    claims: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "type": token_type,
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(claims, get_auth_secret_key(), algorithm=_ALGORITHM)
    return token, claims


def create_token_pair(user: Any) -> tuple[str, dict[str, Any], str, dict[str, Any]]:
    """Повертає (access_token, access_claims, refresh_token, refresh_claims)."""
    access_token, access_claims = _issue_token(
        user, "access", timedelta(minutes=get_access_token_expire_minutes())
    )
    refresh_token, refresh_claims = _issue_token(
        user, "refresh", timedelta(days=get_refresh_token_expire_days())
    )
    return access_token, access_claims, refresh_token, refresh_claims


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(token, get_auth_secret_key(), algorithms=[_ALGORITHM])
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError("Недійсний токен") from exc
    if claims.get("type") != expected_type:
        raise InvalidTokenError(f"Очікувався токен типу {expected_type}")
    if not claims.get("sub") or not claims.get("jti") or not claims.get("exp"):
        raise InvalidTokenError("Токен не містить обов'язкових claims")
    if int(claims["exp"]) <= int(datetime.now(timezone.utc).timestamp()):
        raise InvalidTokenError("Термін дії токена вийшов")
    return claims
