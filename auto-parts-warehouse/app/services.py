"""Сервісний шар: бізнес-операції над лічильником доступних одиниць
і (лабораторна 5) акаунти, токени та перевірка власника.

Про гонку на лічильнику (лабораторна 4) — див. `IssueService.issue_part`:
списання виконується одним атомарним UPDATE з умовою в стейтменті, без
читання лічильника в Python.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_access_token_expire_minutes
from app.models import ROLE_USER, Account, Part, PartIssue, Workshop
from app.repositories.accounts import AccountRepository
from app.repositories.issues import with_owner_scope
from app.security import (
    InvalidTokenError,
    create_token_pair,
    decode_token,
    hash_password,
    verify_password,
)


class NotFoundError(Exception):
    """Сутність за вказаним id не існує (або не належить актору)."""


class InsufficientStockError(Exception):
    """На складі менше одиниць, ніж запитується у видачі."""


class AlreadyReturnedError(Exception):
    """Видача вже завершена поверненням."""


class EmailAlreadyRegisteredError(Exception):
    """Акаунт із таким email уже існує."""


class InvalidCredentialsError(Exception):
    """Неправильний email або пароль (єдине повідомлення без підказок)."""


class AuthTokenError(Exception):
    """Токен недійсний, прострочений або відкликаний."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _claims_expires_at(claims: dict) -> datetime:
    return datetime.fromtimestamp(int(claims["exp"]), tz=timezone.utc)


class IssueService:
    """Операції видачі/повернення. Транзакцію не комітить — це робить
    залежність ``get_db`` (межа транзакції) або ``session_scope``.

    ``actor`` — акаунт, що виконує операцію (лабораторна 5). Для замовника
    (роль ``user``) умова ``owner_id = actor.id`` потрапляє в кожен запит
    (див. ``with_owner_scope``); чужа видача тоді просто «не знайдена».
    ``actor=None`` — довірений внутрішній виклик (скрипти демо, тести).
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def issue_part(
        self,
        *,
        part_id: int,
        workshop_id: int,
        quantity: int,
        issued_at: datetime | None = None,
        owner_id: int | None = None,
        actor: Account | None = None,
    ) -> PartIssue:
        if quantity <= 0:
            raise ValueError("quantity має бути більшою за нуль")

        # Власник заявки: замовник завжди сам собі власник; персонал може
        # призначити власника явно або створити заявку на себе.
        if actor is not None and actor.role == ROLE_USER:
            resolved_owner_id: int | None = actor.id
        elif owner_id is not None:
            resolved_owner_id = owner_id
        elif actor is not None:
            resolved_owner_id = actor.id
        else:
            resolved_owner_id = None

        # Перевірки існування — не читання лічильника, гонки тут немає.
        if self._session.scalar(select(Workshop.id).where(Workshop.id == workshop_id)) is None:
            raise NotFoundError(f"цех id={workshop_id} не знайдено")
        if self._session.scalar(select(Part.id).where(Part.id == part_id)) is None:
            raise NotFoundError(f"деталь id={part_id} не знайдено")
        if resolved_owner_id is not None and (
            self._session.scalar(select(Account.id).where(Account.id == resolved_owner_id))
            is None
        ):
            raise NotFoundError(f"акаунт id={resolved_owner_id} не знайдено")

        # Атомарне списання: умова «вистачає запасу» перевіряється БД
        # у тому самому стейтменті, що й списання, — гонці немає де вклинитись.
        result = self._session.execute(
            update(Part)
            .where(Part.id == part_id, Part.quantity_available >= quantity)
            .values(quantity_available=Part.quantity_available - quantity)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise InsufficientStockError(
                f"недостатньо одиниць деталі id={part_id}: запитується {quantity}"
            )

        issue = PartIssue(
            part_id=part_id,
            workshop_id=workshop_id,
            owner_id=resolved_owner_id,
            quantity=quantity,
            issued_at=issued_at or _utcnow(),
        )
        self._session.add(issue)
        self._session.flush()
        return issue

    def return_part(
        self, *, issue_id: int, returned_at: datetime | None = None, actor: Account | None = None
    ) -> PartIssue:
        returned_at = returned_at or _utcnow()

        stmt = select(
            PartIssue.part_id, PartIssue.quantity, PartIssue.issued_at, PartIssue.returned_at
        ).where(PartIssue.id == issue_id)
        stmt = with_owner_scope(stmt, actor)
        row = self._session.execute(stmt).first()
        if row is None:
            raise NotFoundError(f"видача id={issue_id} не знайдена")
        part_id, quantity, issued_at, existing_returned_at = row
        if existing_returned_at is not None:
            raise AlreadyReturnedError(f"видача id={issue_id} вже повернена")
        if returned_at.replace(tzinfo=None) < issued_at.replace(tzinfo=None):
            raise ValueError("returned_at не може бути раніше за issued_at")

        # Атомарно переводимо видачу в стан «повернуто»: WHERE returned_at IS NULL
        # гарантує, що два паралельні повернення однієї видачі не нарахують
        # запас двічі; умова власника — для ролі user.
        update_stmt = update(PartIssue).where(
            PartIssue.id == issue_id, PartIssue.returned_at.is_(None)
        )
        update_stmt = with_owner_scope(update_stmt, actor)
        result = self._session.execute(
            update_stmt.values(returned_at=returned_at).execution_options(
                synchronize_session=False
            )
        )
        if result.rowcount != 1:
            # per-owner запит програв гонку або видачу щойно повернули
            raise AlreadyReturnedError(f"видача id={issue_id} вже повернена")

        self._session.execute(
            update(Part)
            .where(Part.id == part_id)
            .values(quantity_available=Part.quantity_available + quantity)
            .execution_options(synchronize_session=False)
        )
        self._session.flush()
        self._session.expire_all()
        issue = self._session.get(PartIssue, issue_id)
        assert issue is not None  # щойно оновили цей рядок у тій самій транзакції
        return issue

    def update_issue_notes(
        self, *, issue_id: int, notes: str | None, actor: Account | None = None
    ) -> PartIssue:
        """Зміна примітки заявки; для замовника умова власника — в UPDATE."""
        stmt = update(PartIssue).where(PartIssue.id == issue_id)
        stmt = with_owner_scope(stmt, actor)
        result = self._session.execute(
            stmt.values(notes=notes).execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise NotFoundError(f"видача id={issue_id} не знайдена")
        self._session.flush()
        self._session.expire_all()
        issue = self._session.get(PartIssue, issue_id)
        assert issue is not None
        return issue

    def delete_issue(self, *, issue_id: int, actor: Account | None = None) -> None:
        """Видалення заявки; незавершена видача повертає одиниці на склад
        у тій самій транзакції. Умова власника — в SELECT і в DELETE."""
        stmt = select(
            PartIssue.part_id, PartIssue.quantity, PartIssue.returned_at
        ).where(PartIssue.id == issue_id)
        stmt = with_owner_scope(stmt, actor)
        row = self._session.execute(stmt).first()
        if row is None:
            raise NotFoundError(f"видача id={issue_id} не знайдена")
        part_id, quantity, returned_at = row

        delete_stmt = delete(PartIssue).where(PartIssue.id == issue_id)
        delete_stmt = with_owner_scope(delete_stmt, actor)
        result = self._session.execute(
            delete_stmt.execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise NotFoundError(f"видача id={issue_id} не знайдена")

        if returned_at is None:
            self._session.execute(
                update(Part)
                .where(Part.id == part_id)
                .values(quantity_available=Part.quantity_available + quantity)
                .execution_options(synchronize_session=False)
            )
        self._session.flush()


class AuthService:
    """Реєстрація, вхід, оновлення та відкликання токенів (лабораторна 5)."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._accounts = AccountRepository(session)

    def register(
        self,
        *,
        email: str,
        password: str,
        full_name: str | None = None,
        role: str = ROLE_USER,
    ) -> Account:
        normalized = email.strip().lower()
        if self._accounts.get_by_email(normalized) is not None:
            raise EmailAlreadyRegisteredError("Акаунт із таким email уже існує")
        account = Account(
            email=normalized,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
        )
        try:
            return self._accounts.create(account)
        except IntegrityError as exc:  # гонка двох реєстрацій одного email
            raise EmailAlreadyRegisteredError("Акаунт із таким email уже існує") from exc

    def authenticate(self, *, email: str, password: str) -> Account:
        account = self._accounts.get_by_email(email.strip().lower())
        if (
            account is None
            or not account.is_active
            or not verify_password(password, account.password_hash)
        ):
            raise InvalidCredentialsError("Неправильний email або пароль")
        return account

    def _token_pair(self, user: Account) -> dict:
        access_token, _access_claims, refresh_token, _refresh_claims = create_token_pair(user)
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": get_access_token_expire_minutes() * 60,
        }

    def login(self, *, email: str, password: str) -> dict:
        user = self.authenticate(email=email, password=password)
        return self._token_pair(user)

    def refresh(self, *, refresh_token: str) -> dict:
        """Ротація: старий refresh відкликається, видається нова пара."""
        try:
            claims = decode_token(refresh_token, expected_type="refresh")
        except InvalidTokenError as exc:
            raise AuthTokenError("Недійсний refresh-токен") from exc
        if self._accounts.is_token_revoked(claims["jti"]):
            raise AuthTokenError("Refresh-токен відкликано")
        user = self._accounts.get_by_id(int(claims["sub"]))
        if user is None or not user.is_active:
            raise AuthTokenError("Обліковий запис не існує або неактивний")
        self._accounts.revoke_token(
            jti=claims["jti"],
            token_type="refresh",
            user_id=user.id,
            expires_at=_claims_expires_at(claims),
        )
        return self._token_pair(user)

    def logout(
        self,
        *,
        user: Account,
        access_claims: dict,
        refresh_token: str | None = None,
    ) -> None:
        """Відкликає поточний access і, якщо передано, refresh-токен."""
        self._accounts.revoke_token(
            jti=access_claims["jti"],
            token_type="access",
            user_id=user.id,
            expires_at=_claims_expires_at(access_claims),
        )
        if refresh_token:
            try:
                claims = decode_token(refresh_token, expected_type="refresh")
            except InvalidTokenError as exc:
                raise AuthTokenError("Недійсний refresh-токен") from exc
            if int(claims["sub"]) != user.id:
                raise AuthTokenError("Refresh-токен належить іншому користувачу")
            self._accounts.revoke_token(
                jti=claims["jti"],
                token_type="refresh",
                user_id=user.id,
                expires_at=_claims_expires_at(claims),
            )
