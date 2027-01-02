"""Єдиний формат помилки (RFC 9457 Problem Details), лабораторна 6.

Каталог видів помилок (7 категорій; категорія conflict має три підтипи):

===================  ======  ============================================  ==================
Категорія            Статус  `type`                                        Джерело
===================  ======  ============================================  ==================
validation           422     ``.../validation-error``                      вхідні дані
conflict             409     ``.../insufficient-stock``                    деталі немає на залишку
                     409     ``.../issue-already-completed``               операція за виконаною заявкою
                     409     ``.../duplicate-resource``                    унікальність (sku/email/code)
not-found            404     ``.../not-found``                             об'єкт відсутній / чужий
unauthorized         401     ``.../unauthorized``                          токен відсутній/недійсний/відкликаний
forbidden            403     ``.../forbidden``                             роль не дозволена
gone                 410     ``.../gone``                                  v1 після Sunset
service-unavailable  503     ``.../service-unavailable``                   БД/залежність недоступна
===================  ======  ============================================  ==================

Кожен вид 409 має власні додаткові поля (`part_id`, `requested_quantity`,
`available_quantity` — для залишку; `issue_id`, `returned_at`, `owner_id` —
для виконаної заявки; `resource`, `field`, `value` — для дублів).

Зареєстровано чотири обробники винятків (`register_error_handlers`):
доменні `AppError`, валідація FastAPI/Pydantic, `HTTPException` (зокрема
невідомі маршрути) та `SQLAlchemyError` → 503 із `Retry-After`.
Тіла відповідей не містять трасувань і внутрішніх деталей винятків.

`RequestIdMiddleware` — проміжний обробник із ідентифікатором випадку:
бере/генерує `X-Request-ID`, кладе його в `request.state` (звідти значення
потрапляє в поле `request_id` тіла Problem) і в однойменний заголовок.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_CONTENT_TYPE = "application/problem+json"
PROBLEM_BASE_URL = "https://api.auto-parts-warehouse.example/problems"

VALIDATION_ERROR_TYPE = f"{PROBLEM_BASE_URL}/validation-error"
INSUFFICIENT_STOCK_TYPE = f"{PROBLEM_BASE_URL}/insufficient-stock"
ISSUE_ALREADY_COMPLETED_TYPE = f"{PROBLEM_BASE_URL}/issue-already-completed"
DUPLICATE_RESOURCE_TYPE = f"{PROBLEM_BASE_URL}/duplicate-resource"
CONFLICT_TYPE = f"{PROBLEM_BASE_URL}/conflict"
NOT_FOUND_TYPE = f"{PROBLEM_BASE_URL}/not-found"
UNAUTHORIZED_TYPE = f"{PROBLEM_BASE_URL}/unauthorized"
FORBIDDEN_TYPE = f"{PROBLEM_BASE_URL}/forbidden"
GONE_TYPE = f"{PROBLEM_BASE_URL}/gone"
SERVICE_UNAVAILABLE_TYPE = f"{PROBLEM_BASE_URL}/service-unavailable"

#: Каталог видів помилок: категорія -> статус і підтипи (див. таблицю вище).
ERROR_CATALOG: dict[str, dict[str, Any]] = {
    "validation": {"status": 422, "types": [VALIDATION_ERROR_TYPE]},
    "conflict": {
        "status": 409,
        "types": [INSUFFICIENT_STOCK_TYPE, ISSUE_ALREADY_COMPLETED_TYPE, DUPLICATE_RESOURCE_TYPE, CONFLICT_TYPE],
    },
    "not-found": {"status": 404, "types": [NOT_FOUND_TYPE]},
    "unauthorized": {"status": 401, "types": [UNAUTHORIZED_TYPE]},
    "forbidden": {"status": 403, "types": [FORBIDDEN_TYPE]},
    "gone": {"status": 410, "types": [GONE_TYPE]},
    "service-unavailable": {"status": 503, "types": [SERVICE_UNAVAILABLE_TYPE]},
}


class FieldError(BaseModel):
    """Одна помилка поля (для 422): без введеного значення (щоб не світити паролі)."""

    field: str | None = None
    message: str
    code: str | None = None


class Problem(BaseModel):
    """Problem Details (RFC 9457). Дозволяє додаткові видоспецифічні поля."""

    model_config = ConfigDict(extra="allow")

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    request_id: str | None = None
    errors: list[FieldError] | None = None


def problem(
    status: int,
    title: str,
    detail: str | None = None,
    *,
    type_uri: str = "about:blank",
    instance: str | None = None,
    request_id: str | None = None,
    errors: list[FieldError] | None = None,
    **extra: Any,
) -> Problem:
    """Фабрика Problem: єдиний спосіб зібрати тіло помилки."""
    return Problem(
        type=type_uri,
        title=title,
        status=status,
        detail=detail,
        instance=instance,
        request_id=request_id,
        errors=errors,
        **extra,
    )


def _request_id(request: Request | None) -> str | None:
    if request is None:
        return None
    return getattr(request.state, "request_id", None)


class AppError(Exception):
    """Базовий доменний виняток: сам знає свій Problem-опис."""

    status_code: int = 500
    problem_type: str = "about:blank"
    title: str = "Внутрішня помилка сервера"

    def __init__(self, detail: str | None = None, **extra: Any) -> None:
        self.detail = detail or self.title
        self.extra = extra
        super().__init__(self.detail)

    def to_problem(self, request: Request | None = None) -> Problem:
        extra = dict(self.extra)
        instance = extra.pop("instance", None)
        if instance is None and request is not None:
            instance = request.url.path
        errors = extra.pop("errors", None)
        return problem(
            status=self.status_code,
            title=self.title,
            detail=self.detail,
            type_uri=self.problem_type,
            instance=instance,
            request_id=_request_id(request),
            errors=errors,
            **extra,
        )


class ValidationProblemError(AppError):
    status_code = 422
    problem_type = VALIDATION_ERROR_TYPE
    title = "Помилка валідації запиту"

    def __init__(
        self,
        detail: str | None = None,
        *,
        errors: list[FieldError] | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(
            detail or "Один або кілька полів запиту недійсні",
            errors=errors or [FieldError(message="Недійсний запит", code="invalid")],
            **extra,
        )


class NotFoundError(AppError):
    status_code = 404
    problem_type = NOT_FOUND_TYPE
    title = "Ресурс не знайдено"

    def __init__(
        self,
        detail: str | None = None,
        *,
        resource: str | None = None,
        resource_id: Any = None,
        **extra: Any,
    ) -> None:
        if detail is None:
            if resource is not None and resource_id is not None:
                detail = f"Не знайдено: {resource} id={resource_id}"
            elif resource is not None:
                detail = f"Не знайдено: {resource}"
        if resource is not None:
            extra.setdefault("resource", resource)
        if resource_id is not None:
            extra.setdefault("resource_id", resource_id)
        super().__init__(detail, **extra)


class UnauthorizedError(AppError):
    status_code = 401
    problem_type = UNAUTHORIZED_TYPE
    title = "Не авторизовано"


class ForbiddenError(AppError):
    status_code = 403
    problem_type = FORBIDDEN_TYPE
    title = "Доступ заборонено"


class ConflictError(AppError):
    status_code = 409
    problem_type = CONFLICT_TYPE
    title = "Конфлікт ресурсу"


class DuplicateResourceError(ConflictError):
    problem_type = DUPLICATE_RESOURCE_TYPE
    title = "Дубль ресурсу"

    def __init__(
        self,
        detail: str | None = None,
        *,
        resource: str | None = None,
        field: str | None = None,
        value: Any = None,
        **extra: Any,
    ) -> None:
        if resource is not None:
            extra.setdefault("resource", resource)
        if field is not None:
            extra.setdefault("field", field)
        if value is not None:
            extra.setdefault("value", value)
        super().__init__(detail, **extra)


class InsufficientStockError(ConflictError):
    """409: деталі немає на залишку в потрібній кількості (власні поля)."""

    problem_type = INSUFFICIENT_STOCK_TYPE
    title = "Недостатньо одиниць на складі"

    def __init__(
        self,
        detail: str | None = None,
        *,
        part_id: int | None = None,
        requested_quantity: int | None = None,
        available_quantity: int | None = None,
        **extra: Any,
    ) -> None:
        if detail is None and part_id is not None:
            detail = f"Не вистачає одиниць деталі id={part_id} на складі"
        if part_id is not None:
            extra.setdefault("part_id", part_id)
        if requested_quantity is not None:
            extra.setdefault("requested_quantity", requested_quantity)
        if available_quantity is not None:
            extra.setdefault("available_quantity", available_quantity)
        super().__init__(detail, **extra)


class IssueAlreadyCompletedError(ConflictError):
    """409: операція за вже виконаною (поверненою) заявкою (власні поля)."""

    problem_type = ISSUE_ALREADY_COMPLETED_TYPE
    title = "Заявку вже виконано"

    def __init__(
        self,
        detail: str | None = None,
        *,
        issue_id: int | None = None,
        returned_at: datetime | str | None = None,
        owner_id: int | None = None,
        **extra: Any,
    ) -> None:
        if detail is None and issue_id is not None:
            detail = f"Видачу id={issue_id} уже завершено поверненням"
        if issue_id is not None:
            extra.setdefault("issue_id", issue_id)
        if returned_at is not None:
            extra.setdefault(
                "returned_at",
                returned_at.isoformat() if isinstance(returned_at, datetime) else returned_at,
            )
        if owner_id is not None:
            extra.setdefault("owner_id", owner_id)
        super().__init__(detail, **extra)


#: Сумісний синонім (назва з лабораторної 4 / попередніх тестів).
AlreadyReturnedError = IssueAlreadyCompletedError


class GoneError(AppError):
    """410: версія API виведена з експлуатації після Sunset."""

    status_code = 410
    problem_type = GONE_TYPE
    title = "Версія API більше не підтримується"

    def __init__(
        self,
        detail: str | None = None,
        *,
        successor_version: str | None = None,
        sunset: str | None = None,
        **extra: Any,
    ) -> None:
        self.successor_version = successor_version
        self.sunset = sunset
        if successor_version is not None:
            extra.setdefault("successor_version", successor_version)
        if sunset is not None:
            extra.setdefault("sunset", sunset)
        super().__init__(detail, **extra)


class ServiceUnavailableError(AppError):
    status_code = 503
    problem_type = SERVICE_UNAVAILABLE_TYPE
    title = "Сервіс тимчасово недоступний"

    def __init__(
        self, detail: str | None = None, *, retry_after: int = 5, **extra: Any
    ) -> None:
        self.retry_after = retry_after
        extra.setdefault("retry_after", retry_after)
        super().__init__(
            detail or "Сервіс тимчасово недоступний. Спробуйте пізніше.", **extra
        )


# --- Обробники винятків -------------------------------------------------------


def _problem_response(problem_body: Problem, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=problem_body.status,
        content=problem_body.model_dump(mode="json", exclude_none=True),
        media_type=PROBLEM_CONTENT_TYPE,
        headers=headers,
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    headers: dict[str, str] = {}
    if isinstance(exc, ServiceUnavailableError):
        headers["Retry-After"] = str(exc.retry_after)
    if isinstance(exc, GoneError):
        if exc.sunset:
            headers["Sunset"] = exc.sunset
        if exc.successor_version:
            headers["Link"] = f'<{exc.successor_version}>; rel="successor-version"'
    return _problem_response(exc.to_problem(request), headers=headers or None)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    field_errors: list[FieldError] = []
    for error in exc.errors():
        loc = error.get("loc") or ()
        # loc має вигляд ('body', 'email') / ('query', 'limit') / ('path', 'id')
        field = ".".join(str(part) for part in loc[1:]) or None
        field_errors.append(
            FieldError(field=field, message=str(error.get("msg", "Недійсне поле")), code=str(error.get("type")))
        )
    body = problem(
        status=422,
        title="Помилка валідації запиту",
        detail="Один або кілька полів запиту недійсні",
        type_uri=VALIDATION_ERROR_TYPE,
        instance=request.url.path,
        request_id=_request_id(request),
        errors=field_errors,
    )
    return _problem_response(body)


_HTTP_STATUS_PROBLEMS: dict[int, tuple[str, str]] = {
    401: (UNAUTHORIZED_TYPE, "Не авторизовано"),
    403: (FORBIDDEN_TYPE, "Доступ заборонено"),
    404: (NOT_FOUND_TYPE, "Ресурс не знайдено"),
    405: ("about:blank", "Метод не дозволено"),
    409: (CONFLICT_TYPE, "Конфлікт ресурсу"),
    410: (GONE_TYPE, "Версія API більше не підтримується"),
    422: (VALIDATION_ERROR_TYPE, "Помилка валідації запиту"),
    503: (SERVICE_UNAVAILABLE_TYPE, "Сервіс тимчасово недоступний"),
}


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    type_uri, title = _HTTP_STATUS_PROBLEMS.get(exc.status_code, ("about:blank", "Помилка запиту"))
    detail = exc.detail if isinstance(exc.detail, str) else title
    body = problem(
        status=exc.status_code,
        title=title,
        detail=detail,
        type_uri=type_uri,
        instance=request.url.path,
        request_id=_request_id(request),
    )
    headers = dict(exc.headers) if exc.headers else None
    if exc.status_code == 503 and headers is None:
        headers = {"Retry-After": "5"}
    return _problem_response(body, headers=headers)


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """БД недоступна → 503 із Retry-After, без деталей внутрішньої помилки."""
    _ = exc  # не віддаємо ні текст SQL-помилки, ні трасування
    body = problem(
        status=503,
        title="Сервіс тимчасово недоступний",
        detail="База даних тимчасово недоступна. Спробуйте пізніше.",
        type_uri=SERVICE_UNAVAILABLE_TYPE,
        instance=request.url.path,
        request_id=_request_id(request),
        retry_after=5,
    )
    return _problem_response(body, headers={"Retry-After": "5"})


def register_error_handlers(app: Any) -> None:
    """Чотири обробники: AppError, валідація, HTTPException, SQLAlchemyError."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)


# --- Проміжний обробник із ідентифікатором випадку -----------------------------


class RequestIdMiddleware:
    """Чистий ASGI middleware: X-Request-ID на запит і на відповідь."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        raw = headers.get(b"x-request-id", b"").decode("latin-1").strip()
        request_id = raw[:128] if raw else _new_request_id()
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                response_headers = list(message.get("headers") or [])
                if not any(name.lower() == b"x-request-id" for name, _ in response_headers):
                    response_headers.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": response_headers}
            await send(message)

        await self.app(scope, receive, send_wrapper)


def _new_request_id() -> str:
    import uuid

    return uuid.uuid4().hex


__all__ = [
    "ERROR_CATALOG",
    "PROBLEM_CONTENT_TYPE",
    "FieldError",
    "Problem",
    "AppError",
    "ValidationProblemError",
    "NotFoundError",
    "UnauthorizedError",
    "ForbiddenError",
    "ConflictError",
    "DuplicateResourceError",
    "InsufficientStockError",
    "IssueAlreadyCompletedError",
    "AlreadyReturnedError",
    "GoneError",
    "ServiceUnavailableError",
    "problem",
    "register_error_handlers",
    "RequestIdMiddleware",
]
