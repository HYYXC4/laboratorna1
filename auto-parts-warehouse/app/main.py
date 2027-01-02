"""HTTP API складу автозапчастин (FastAPI), лабораторні 4–7.

Лабораторні 5–6: акаунти/JWT/ролі; єдиний формат помилки Problem; версіонування
ресурсу Part (v1 із сумісною зміною `unit`, несумісна v2, Deprecation/Sunset/410).

Лабораторна 7: повна документація OpenAPI —
* метадані застосунку (версія, опис, перелік серверів);
* теги з описами на всі групи маршрутів (`tags_metadata`);
* імена операцій за правилом `<група>_<дія>[_v1|_v2]` — явний `operation_id`
  на кожному маршруті (стабільні імена для згенерованого клієнта);
* `summary` + `description` + схема відповіді на кожному маршруті;
* усі реальні коди відповідей, де помилки — схема єдиного формату Problem;
* приклад на кожну вхідну схему (`json_schema_extra` у `app/schemas.py`)
  та набори названих прикладів (`openapi_examples`) на ключових маршрутах.
Фіксована копія специфікації — `spec.json` у корені проєкту (тест на дрейф
у `tests/test_openapi.py`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, FastAPI, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_parts_v1_deprecation_date, get_parts_v1_sunset
from app.db import get_db
from app.deps import get_current_claims, get_current_user, require_role
from app.errors import (
    ConflictError,
    DuplicateResourceError,
    FieldError,
    GoneError,
    NotFoundError,
    Problem,
    RequestIdMiddleware,
    ValidationProblemError,
    register_error_handlers,
)
from app.models import ROLE_EMPLOYEE, Account, Part, PartIssue, Workshop
from app.repositories import AccountRepository, IssueRepository, PartRepository, WorkshopRepository
from app.schemas import (
    AccountCreateRequest,
    AccountOut,
    AccountUpdateRequest,
    IssueCreate,
    IssueOut,
    IssueReturn,
    IssueUpdate,
    LoginRequest,
    LogoutRequest,
    PartCreate,
    PartOut,
    PartUpdate,
    PartV2Out,
    RefreshRequest,
    RegisterRequest,
    SummaryOut,
    TokenPairOut,
    WorkshopCreate,
    WorkshopOut,
)
from app.services import AuthService, IssueService

# --- Метадані OpenAPI (лабораторна 7) -------------------------------------------

TAGS_METADATA: list[dict[str, Any]] = [
    {
        "name": "auth",
        "description": (
            "Публічна реєстрація, вхід за email і паролем, оновлення (ротація) "
            "та відкликання (logout) JWT-токенів, профіль поточного користувача. "
            "Ролі: `user` — замовник, `employee` — комірник, `admin` — адміністратор."
        ),
    },
    {
        "name": "parts",
        "description": (
            "Каталог автозапчастин. Версія v1: `quantity_available` плюс сумісно "
            "додана одиниця виміру `unit`; відповіді несуть заголовки "
            "`Deprecation`/`Sunset`, після Sunset v1 відповідає 410 Gone. "
            "Версія v2 (несумісна схема): кількість та одиниця окремими полями "
            "`quantity` і `unit`."
        ),
    },
    {
        "name": "workshops",
        "description": "Довідник цехів-виконавців, яким видаються деталі зі складу.",
    },
    {
        "name": "issues",
        "description": (
            "Заявки на видачу деталей: списання залишку при створенні, повернення "
            "на склад. Замовник бачить і змінює лише власні заявки (`owner_id = я`, "
            "умова в SQL); чужа заявка для нього — 404."
        ),
    },
    {
        "name": "admin",
        "description": (
            "Адміністрування, лише роль `admin` (закрито на рівні роутера): "
            "номенклатура, цехи, акаунти й ролі користувачів."
        ),
    },
    {
        "name": "stats",
        "description": "Зведення по складу для персоналу (`employee`, `admin`).",
    },
    {"name": "health", "description": "Публічна перевірка живості сервісу."},
]

API_DESCRIPTION = """
API складу автозапчастин: каталог деталей і цехів, заявки на видачу зі складу
(списання залишку), акаунти трьох ролей — замовник (`user`), комірник
(`employee`), адміністратор (`admin`).

**Авторизація.** Публічні лише `POST /auth/register`, `POST /auth/login`,
`POST /auth/refresh` і `GET /health`. Решта маршрутів вимагає access-токен:
`Authorization: Bearer <токен>`. Refresh-токен ротується при оновленні,
logout відкликає обидва токени.

**Помилки.** Усі помилки — один формат RFC 9457 Problem
(`application/problem+json`): `type`, `title`, `status`, `detail`,
`instance`, `request_id`. Для 422 поле `errors[]` містить per-field деталі;
для 409 — видоспецифічні поля (`part_id`, `requested_quantity`,
`available_quantity` або `issue_id`, `returned_at`, `owner_id`).
Кожна відповідь має заголовок `X-Request-ID` (echo клієнтського або
згенерований) — те саме значення є в полі `request_id` тіла помилки.

**Версіонування.** Ресурс `Part`: v1 сумісно розширено полем `unit`;
v2 — несумісна схема (`quantity` і `unit` окремими полями). v1 анонсує
виведення заголовками `Deprecation`/`Sunset`; після Sunset — 410 Gone.

**Пагинація.** Списки: `limit` (1–1000, за замовчуванням 100) та `offset`.
Фільтрів за ключами JSONB-колонки `parts.attributes` немає — кожен параметр
відповідає окремій колонці.
"""

def _create_app() -> FastAPI:
    """FastAPI до 0.170 приймав `tags_metadata`, новіші — `openapi_tags`."""
    kwargs: dict[str, Any] = {
        "title": "Склад автозапчастин",
        "version": "3.1.0",
        "description": API_DESCRIPTION,
        "servers": [
            {"url": "http://localhost:8000", "description": "Локальний сервер розробки"},
            {
                "url": "https://api.auto-parts-warehouse.example",
                "description": "Продакшн (демо)",
            },
        ],
    }
    try:
        return FastAPI(**kwargs, openapi_tags=TAGS_METADATA)
    except TypeError:
        return FastAPI(**kwargs, tags_metadata=TAGS_METADATA)  # type: ignore[call-arg]


app = _create_app()
app.add_middleware(RequestIdMiddleware)
register_error_handlers(app)

# Правило імен операцій: operationId = "<група>_<дія>[_v1|_v2]" (snake_case),
# група = теґ маршруту. Імена стабільні й використовуються згенерованим клієнтом.
auth_router = APIRouter(prefix="/auth", tags=["auth"])
parts_router = APIRouter(
    tags=["parts"], dependencies=[Depends(get_current_user)]
)
workshops_router = APIRouter(
    tags=["workshops"], dependencies=[Depends(get_current_user)]
)
issues_router = APIRouter(
    tags=["issues"], dependencies=[Depends(get_current_user)]
)
admin_router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role("admin"))],
)
staff_router = APIRouter(
    tags=["stats"], dependencies=[Depends(require_role(ROLE_EMPLOYEE, "admin"))]
)

# --- Реальні коди помилок зі схемою Problem (лабораторні 6–7) -----------------

ERROR_DESCRIPTIONS: dict[int, str] = {
    401: "Не авторизовано: access-токен відсутній, недійсний або відкликаний (Problem).",
    403: "Заборонено: роль поточного акаунта не дозволена для цього маршруту (Problem).",
    404: "Ресурс не знайдено або недоступний поточному користувачу (Problem).",
    409: (
        "Конфлікт стану ресурсу: недостатньо одиниць на залишку, заявку вже "
        "завершено або дубль унікального поля (Problem із видоспецифічними "
        "полями: part_id/requested_quantity/available_quantity, "
        "issue_id/returned_at/owner_id, resource/field/value)."
    ),
    422: "Помилка валідації запиту: Problem із полем errors[] ({field, message, code}).",
    410: "Версію v1 ресурсу виведено з експлуатації після Sunset; використовуйте /v2/parts (Problem).",
    503: "Сервіс тимчасово недоступний; заголовок Retry-After підказує паузу перед повтором (Problem).",
}


def _errors(*codes: int) -> dict[int, dict[str, Any]]:
    """responses із єдиною схемою помилки Problem для перелічених кодів."""
    return {
        code: {"model": Problem, "description": ERROR_DESCRIPTIONS[code]} for code in codes
    }


@app.get(
    "/health",
    tags=["health"],
    operation_id="health_check",
    summary="Перевірка живості сервісу",
    description="Публічний маршрут без авторизації: повертає `{\"status\": \"ok\"}`, "
    "якщо застосунок відповідає. Заголовок `X-Request-ID` додає middleware.",
    responses={200: {"description": "Сервіс працює"}},
)
def health() -> dict[str, str]:
    return {"status": "ok"}


# -- Версіонування ресурсу Part (лабораторна 6) --------------------------------


def _http_date(moment: datetime) -> str:
    return format_datetime(moment.astimezone(timezone.utc), usegmt=True)


def _add_v1_deprecation_headers(response: Response) -> None:
    response.headers["Deprecation"] = _http_date(get_parts_v1_deprecation_date())
    response.headers["Sunset"] = _http_date(get_parts_v1_sunset())
    response.headers["Link"] = '</v2/parts>; rel="successor-version"'


def _ensure_v1_parts_active() -> None:
    sunset = get_parts_v1_sunset()
    if datetime.now(timezone.utc) >= sunset:
        raise GoneError(
            "Версію v1 ресурсу parts виведено з експлуатації. Використовуйте /v2/parts",
            successor_version="/v2/parts",
            sunset=_http_date(sunset),
        )


def _to_part_v2(part: Part) -> PartV2Out:
    return PartV2Out(
        id=part.id,
        sku=part.sku,
        name=part.name,
        category=part.category,
        manufacturer=part.manufacturer,
        condition=part.condition,
        quantity=part.quantity_available,
        unit=part.unit,
        minimum_stock=part.minimum_stock,
        unit_price=part.unit_price,
        attributes=part.attributes,
        created_at=part.created_at,
    )


# -- Аутентифікація ----------------------------------------------------------


@auth_router.post(
    "/register",
    response_model=AccountOut,
    status_code=201,
    operation_id="auth_register",
    summary="Реєстрація нового акаунта",
    description="Публічна реєстрація. Роль завжди `user` (замовник); пароль "
    "зберігається лише як PBKDF2-хеш. Дубль email — 409 `duplicate-resource`.",
    responses=_errors(409, 422, 503),
)
def register(payload: RegisterRequest, session: Session = Depends(get_db)) -> Account:
    """Публічна реєстрація: роль завжди `user` (замовник), пароль хешується."""
    return AuthService(session).register(
        email=payload.email, password=payload.password, full_name=payload.full_name
    )


@auth_router.post(
    "/login",
    response_model=TokenPairOut,
    operation_id="auth_login",
    summary="Вхід: отримання пари токенів",
    description="Перевіряє email+пароль і видає access (30 хв) та refresh (7 діб) "
    "токени. Невірні облікові дані — 401 Problem без розкриття, чого саме бракує.",
    responses=_errors(401, 422, 503),
)
def login(
    payload: LoginRequest = Body(
        ...,
        openapi_examples={
            "storekeeper": {
                "summary": "Вхід комірника (демо-акаунт після seed)",
                "value": {"email": "storekeeper@example.com", "password": "store12345"},
            },
            "customer": {
                "summary": "Вхід замовника (демо-акаунт після seed)",
                "value": {"email": "customer@example.com", "password": "user12345"},
            },
        },
    ),
    session: Session = Depends(get_db),
) -> dict:
    return AuthService(session).login(email=payload.email, password=payload.password)


@auth_router.post(
    "/refresh",
    response_model=TokenPairOut,
    operation_id="auth_refresh",
    summary="Оновлення токенів (ротація)",
    description="Обмінює чинний refresh-токен на нову пару; старий refresh "
    "відкликається, тож повторне використання — 401.",
    responses=_errors(401, 422, 503),
)
def refresh(payload: RefreshRequest, session: Session = Depends(get_db)) -> dict:
    return AuthService(session).refresh(refresh_token=payload.refresh_token)


@auth_router.post(
    "/logout",
    status_code=204,
    operation_id="auth_logout",
    summary="Вихід: відкликання токенів",
    description="Відкликає поточний access-токен, а якщо передано refresh-токен — "
    "і його. Успішний вихід: 204 без тіла.",
    responses={204: {"description": "Токени відкликано, тіло відсутнє"}, **_errors(401, 422, 503)},
)
def logout(
    payload: LogoutRequest | None = Body(default=None),
    claims: dict[str, Any] = Depends(get_current_claims),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    AuthService(session).logout(
        user=current_user,
        access_claims=claims,
        refresh_token=payload.refresh_token if payload else None,
    )
    return Response(status_code=204)


@auth_router.get(
    "/me",
    response_model=AccountOut,
    operation_id="auth_me",
    summary="Поточний акаунт",
    description="Повертає профіль автентифікованого користувача за access-токеном.",
    responses=_errors(401, 503),
)
def me(current_user: Account = Depends(get_current_user)) -> Account:
    return current_user


# -- Деталі v1: читання автентифікованим, із Deprecation/Sunset ----------------


@parts_router.get(
    "/parts",
    response_model=list[PartOut],
    operation_id="parts_list_v1",
    summary="Список деталей (v1)",
    description="Каталог деталей версії v1 з фільтрами за колонками (`category`, "
    "`manufacturer`, `condition`, кількість, підрядок у sku/name). Відповідь "
    "несе заголовки `Deprecation`/`Sunset`; після Sunset — 410 Gone.",
    responses=_errors(401, 410, 422, 503),
)
def list_parts(
    response: Response,
    category: str | None = Query(None, description="Фільтр за колонкою category"),
    manufacturer: str | None = Query(None, description="Фільтр за колонкою manufacturer"),
    condition: Literal["new", "used", "refurbished"] | None = Query(
        None, description="Фільтр за колонкою condition (міграція 0002)"
    ),
    min_quantity: int | None = Query(None, description="quantity_available >= min_quantity"),
    max_quantity: int | None = Query(None, description="quantity_available <= max_quantity"),
    low_stock_only: bool = Query(False, description="quantity_available <= minimum_stock"),
    search: str | None = Query(None, description="Підрядок у sku або name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Part]:
    _ensure_v1_parts_active()
    _add_v1_deprecation_headers(response)
    return PartRepository(session).list(
        category=category,
        manufacturer=manufacturer,
        condition=condition,
        min_quantity=min_quantity,
        max_quantity=max_quantity,
        low_stock_only=low_stock_only,
        search=search,
        limit=limit,
        offset=offset,
    )


@parts_router.get(
    "/parts/{part_id}",
    response_model=PartOut,
    operation_id="parts_get_v1",
    summary="Деталь за id (v1)",
    description="Одна деталь у схемі v1 (`quantity_available` + сумісно додана "
    "`unit`). Заголовки `Deprecation`/`Sunset`; після Sunset — 410 Gone.",
    responses=_errors(401, 404, 410, 422, 503),
)
def get_part(
    response: Response, part_id: int, session: Session = Depends(get_db)
) -> Part:
    _ensure_v1_parts_active()
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    return part


# -- Деталі v2: несумісна схема (quantity і unit — окремими полями) -----------


@parts_router.get(
    "/v2/parts",
    response_model=list[PartV2Out],
    operation_id="parts_list_v2",
    summary="Список деталей (v2)",
    description="Каталог деталей версії v2: кількість та одиниця — окремими "
    "полями `quantity` і `unit` (несумісно зі схемою v1 навмисно).",
    responses=_errors(401, 422, 503),
)
def list_parts_v2(
    category: str | None = Query(None, description="Фільтр за колонкою category"),
    manufacturer: str | None = Query(None, description="Фільтр за колонкою manufacturer"),
    condition: Literal["new", "used", "refurbished"] | None = Query(None),
    min_quantity: int | None = Query(None, description="quantity >= min_quantity"),
    max_quantity: int | None = Query(None, description="quantity <= max_quantity"),
    search: str | None = Query(None, description="Підрядок у sku або name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[PartV2Out]:
    parts = PartRepository(session).list(
        category=category,
        manufacturer=manufacturer,
        condition=condition,
        min_quantity=min_quantity,
        max_quantity=max_quantity,
        search=search,
        limit=limit,
        offset=offset,
    )
    return [_to_part_v2(part) for part in parts]


@parts_router.get(
    "/v2/parts/{part_id}",
    response_model=PartV2Out,
    operation_id="parts_get_v2",
    summary="Деталь за id (v2)",
    description="Одна деталь у схемі v2: `quantity` (int) і `unit` — окремі "
    "поля; поля `quantity_available` зі схеми v1 тут немає.",
    responses=_errors(401, 404, 422, 503),
)
def get_part_v2(part_id: int, session: Session = Depends(get_db)) -> PartV2Out:
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    return _to_part_v2(part)


# -- Цехи: читання — усім автентифікованим ------------------------------------


@workshops_router.get(
    "/workshops",
    response_model=list[WorkshopOut],
    operation_id="workshops_list",
    summary="Список цехів",
    description="Довідник цехів із фільтром за активністю та підрядком пошуку "
    "в code/name/responsible_person.",
    responses=_errors(401, 422, 503),
)
def list_workshops(
    is_active: bool | None = Query(None, description="Фільтр за колонкою is_active"),
    search: str | None = Query(None, description="Підрядок у code, name або responsible_person"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Workshop]:
    return WorkshopRepository(session).list(
        is_active=is_active, search=search, limit=limit, offset=offset
    )


@workshops_router.get(
    "/workshops/{workshop_id}",
    response_model=WorkshopOut,
    operation_id="workshops_get",
    summary="Цех за id",
    description="Один цех довідника; відсутній id — 404 Problem.",
    responses=_errors(401, 404, 422, 503),
)
def get_workshop(workshop_id: int, session: Session = Depends(get_db)) -> Workshop:
    workshop = WorkshopRepository(session).get_by_id(workshop_id)
    if workshop is None:
        raise NotFoundError(resource="workshop", resource_id=workshop_id)
    return workshop


# -- Видачі (заявки): доступ за власником — умовою в SQL-запиті ----------------


@issues_router.get(
    "/issues",
    response_model=list[IssueOut],
    operation_id="issues_list",
    summary="Список заявок на видачу",
    description="Заявки з вкладеними деталлю та цехом. Замовник (`user`) бачить "
    "лише власні (`owner_id = я` умовою в SQL), персонал — усі. Фільтри: "
    "part/workshop/owner, статус open/returned, період issued_at.",
    responses=_errors(401, 422, 503),
)
def list_issues(
    part_id: int | None = Query(None, description="Фільтр за колонкою part_id"),
    workshop_id: int | None = Query(None, description="Фільтр за колонкою workshop_id"),
    owner_id: int | None = Query(
        None, description="Фільтр за колонкою owner_id (для замовника — лише власні)"
    ),
    status: Literal["open", "returned"] | None = Query(
        None, description="open — returned_at IS NULL; returned — returned_at IS NOT NULL"
    ),
    issued_from: datetime | None = Query(None, description="issued_at >= issued_from"),
    issued_to: datetime | None = Query(None, description="issued_at <= issued_to"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> list[PartIssue]:
    return IssueRepository(session).list(
        actor=current_user,
        part_id=part_id,
        workshop_id=workshop_id,
        owner_id=owner_id,
        status=status,
        issued_from=issued_from,
        issued_to=issued_to,
        limit=limit,
        offset=offset,
    )


@issues_router.get(
    "/issues/{issue_id}",
    response_model=IssueOut,
    operation_id="issues_get",
    summary="Заявка за id",
    description="Одна заявка з вкладеними деталлю та цехом. Чужа заявка для "
    "замовника — 404 (існування не розкривається).",
    responses=_errors(401, 404, 422, 503),
)
def get_issue(
    issue_id: int,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    issue = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    if issue is None:
        raise NotFoundError(
            detail=f"видача id={issue_id} не знайдена",
            resource="part_issue",
            resource_id=issue_id,
        )
    return issue


@issues_router.post(
    "/issues",
    response_model=IssueOut,
    status_code=201,
    operation_id="issues_create",
    summary="Оформити видачу деталі зі складу",
    description="Атомарно списує кількість із залишку та створює заявку. "
    "Замовник створює заявку на себе; персонал може вказати `owner_id`. "
    "Не вистачає залишку — 409 `insufficient-stock` із полями `part_id`, "
    "`requested_quantity`, `available_quantity`.",
    responses=_errors(401, 404, 409, 422, 503),
)
def create_issue(
    payload: IssueCreate = Body(
        ...,
        openapi_examples={
            "from_stock": {
                "summary": "Видача двох одиниць деталі цеху",
                "value": {"part_id": 1, "workshop_id": 1, "quantity": 2},
            },
            "with_owner": {
                "summary": "Комірник створює заявку для конкретного замовника",
                "value": {"part_id": 1, "workshop_id": 1, "quantity": 1, "owner_id": 3},
            },
        },
    ),
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    issue = IssueService(session).issue_part(
        part_id=payload.part_id,
        workshop_id=payload.workshop_id,
        quantity=payload.quantity,
        issued_at=payload.issued_at,
        owner_id=payload.owner_id,
        actor=current_user,
    )
    created = IssueRepository(session).get_with_nested(issue.id, actor=current_user)
    assert created is not None
    return created


@issues_router.post(
    "/issues/{issue_id}/return",
    response_model=IssueOut,
    operation_id="issues_return",
    summary="Повернути деталь на склад",
    description="Завершує заявку та повертає одиниці на залишок одним "
    "атомарним UPDATE. Повторне повернення — 409 `issue-already-completed`; "
    "дата повернення раніше за видачу — 422.",
    responses=_errors(401, 404, 409, 422, 503),
)
def return_issue(
    issue_id: int,
    payload: IssueReturn,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    IssueService(session).return_part(
        issue_id=issue_id, returned_at=payload.returned_at, actor=current_user
    )
    returned = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    assert returned is not None
    return returned


@issues_router.patch(
    "/issues/{issue_id}",
    response_model=IssueOut,
    operation_id="issues_update",
    summary="Оновити примітку заявки",
    description="Частково змінює заявку власника (примітку). Чужа заявка для "
    "замовника — 404.",
    responses=_errors(401, 404, 422, 503),
)
def update_issue(
    issue_id: int,
    payload: IssueUpdate,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> PartIssue:
    IssueService(session).update_issue_notes(
        issue_id=issue_id, notes=payload.notes, actor=current_user
    )
    updated = IssueRepository(session).get_with_nested(issue_id, actor=current_user)
    assert updated is not None
    return updated


@issues_router.delete(
    "/issues/{issue_id}",
    status_code=204,
    operation_id="issues_delete",
    summary="Видалити заявку",
    description="Видаляє заявку; незавершена видача повертає одиниці на склад "
    "у тій самій транзакції. Успішно — 204 без тіла.",
    responses={204: {"description": "Заявку видалено, тіло відсутнє"}, **_errors(401, 404, 422, 503)},
)
def delete_issue(
    issue_id: int,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    IssueService(session).delete_issue(issue_id=issue_id, actor=current_user)
    return Response(status_code=204)


# -- Адміністрування (лише admin; закрито на рівні роутера) --------------------


@admin_router.post(
    "/parts",
    response_model=PartOut,
    status_code=201,
    operation_id="admin_parts_create",
    summary="Створити деталь (admin)",
    description="Додає позицію номенклатури. Дубль `sku` — 409 "
    "`duplicate-resource`. Відповідь v1 несе заголовки `Deprecation`/`Sunset`.",
    responses=_errors(401, 403, 409, 422, 503),
)
def create_part(
    response: Response,
    payload: PartCreate = Body(
        ...,
        openapi_examples={
            "new_part": {
                "summary": "Нова деталь на склад",
                "value": {
                    "sku": "BRK-1042",
                    "name": "Колодки гальмівні передні",
                    "category": "Гальмівна система",
                    "manufacturer": "Brembo",
                    "condition": "new",
                    "quantity_available": 24,
                    "unit": "компл",
                    "minimum_stock": 4,
                    "unit_price": "1899.99",
                    "attributes": {"OEM": "5Q0698151"},
                },
            },
            "used_part": {
                "summary": "Деталь, що була у вжитку",
                "value": {
                    "sku": "ALT-2210",
                    "name": "Генератор відновлений",
                    "category": "Електрообладнання",
                    "manufacturer": "Valeo",
                    "condition": "used",
                    "quantity_available": 3,
                    "unit": "шт",
                    "minimum_stock": 1,
                    "unit_price": "4200.00",
                    "attributes": {"OEM": "06F903023F"},
                },
            },
        },
    ),
    session: Session = Depends(get_db),
) -> Part:
    _add_v1_deprecation_headers(response)
    part = Part(**payload.model_dump())
    try:
        return PartRepository(session).create(part)
    except IntegrityError as exc:
        raise DuplicateResourceError(
            "Порушено обмеження: sku має бути унікальним",
            resource="part",
            field="sku",
            value=payload.sku,
        ) from exc


@admin_router.patch(
    "/parts/{part_id}",
    response_model=PartOut,
    operation_id="admin_parts_update",
    summary="Оновити деталь (admin)",
    description="Часткове оновлення позиції номенклатури; передаються лише "
    "змінені поля. Порушення цілісності — 409.",
    responses=_errors(401, 403, 404, 409, 422, 503),
)
def update_part(
    part_id: int,
    payload: PartUpdate,
    response: Response,
    session: Session = Depends(get_db),
) -> Part:
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(part, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError(
            "Порушено обмеження цілісності даних", resource="part", resource_id=part_id
        ) from exc
    return part


@admin_router.delete(
    "/parts/{part_id}",
    status_code=204,
    operation_id="admin_parts_delete",
    summary="Видалити деталь (admin)",
    description="Видаляє позицію номенклатури. Деталь із видачами видалити не "
    "можна (RESTRICT) — 409. Успішно — 204 без тіла.",
    responses={204: {"description": "Деталь видалено, тіло відсутнє"}, **_errors(401, 403, 404, 409, 422, 503)},
)
def delete_part(
    part_id: int, response: Response, session: Session = Depends(get_db)
) -> Response:
    _add_v1_deprecation_headers(response)
    part = PartRepository(session).get_by_id(part_id)
    if part is None:
        raise NotFoundError(resource="part", resource_id=part_id)
    try:
        PartRepository(session).delete(part)
    except IntegrityError as exc:
        raise ConflictError(
            "Деталь не можна видалити: на неї є видачі (RESTRICT)",
            resource="part",
            resource_id=part_id,
            reason="has_issues",
        ) from exc
    return Response(status_code=204)


@admin_router.post(
    "/workshops",
    response_model=WorkshopOut,
    status_code=201,
    operation_id="admin_workshops_create",
    summary="Створити цех (admin)",
    description="Додає цех до довідника. Дубль `code` — 409 `duplicate-resource`.",
    responses=_errors(401, 403, 409, 422, 503),
)
def create_workshop(
    payload: WorkshopCreate, session: Session = Depends(get_db)
) -> Workshop:
    workshop = Workshop(**payload.model_dump())
    try:
        return WorkshopRepository(session).create(workshop)
    except IntegrityError as exc:
        raise DuplicateResourceError(
            "Порушено обмеження: code має бути унікальним",
            resource="workshop",
            field="code",
            value=payload.code,
        ) from exc


@admin_router.get(
    "/users",
    response_model=list[AccountOut],
    operation_id="admin_users_list",
    summary="Список акаунтів (admin)",
    description="Усі акаунти з фільтрами за роллю/активністю та підрядком в "
    "email/full_name. Хеші паролів ніколи не повертаються.",
    responses=_errors(401, 403, 422, 503),
)
def list_users(
    role: Literal["user", "employee", "admin"] | None = Query(
        None, description="Фільтр за колонкою role"
    ),
    is_active: bool | None = Query(None, description="Фільтр за колонкою is_active"),
    search: str | None = Query(None, description="Підрядок у email або full_name"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_db),
) -> list[Account]:
    return AccountRepository(session).list(
        role=role, is_active=is_active, search=search, limit=limit, offset=offset
    )


@admin_router.post(
    "/users",
    response_model=AccountOut,
    status_code=201,
    operation_id="admin_users_create",
    summary="Створити акаунт із роллю (admin)",
    description="Єдиний спосіб завести акаунт персоналу: публічна реєстрація "
    "завжди дає роль `user`. Дубль email — 409.",
    responses=_errors(401, 403, 409, 422, 503),
)
def create_user(payload: AccountCreateRequest, session: Session = Depends(get_db)) -> Account:
    return AuthService(session).register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
    )


@admin_router.patch(
    "/users/{user_id}",
    response_model=AccountOut,
    operation_id="admin_users_update",
    summary="Змінити роль/активність акаунта (admin)",
    description="Адміністративне редагування: роль, активність, ім'я. "
    "Деактивація власного акаунта — 422.",
    responses=_errors(401, 403, 404, 409, 422, 503),
)
def update_user(
    user_id: int,
    payload: AccountUpdateRequest,
    current_user: Account = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Account:
    account = AccountRepository(session).get_by_id(user_id)
    if account is None:
        raise NotFoundError(resource="account", resource_id=user_id)
    changes = payload.model_dump(exclude_unset=True)
    if user_id == current_user.id and changes.get("is_active") is False:
        raise ValidationProblemError(
            errors=[
                FieldError(
                    field="is_active",
                    message="Не можна деактивувати власний акаунт",
                    code="cannot_deactivate_self",
                )
            ]
        )
    for field, value in changes.items():
        setattr(account, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError(
            "Порушено обмеження цілісності даних", resource="account", resource_id=user_id
        ) from exc
    return account


# -- Зведення (персонал) -------------------------------------------------------


@staff_router.get(
    "/stats/summary",
    response_model=SummaryOut,
    operation_id="stats_summary",
    summary="Зведення по складу (персонал)",
    description="Лічильники деталей, цехів і заявок та сумарний залишок "
    "одиниць. Доступ — лише `employee` і `admin`.",
    responses=_errors(401, 403, 503),
)
def summary(session: Session = Depends(get_db)) -> SummaryOut:
    return SummaryOut(
        parts_count=session.scalar(select(func.count()).select_from(Part)) or 0,
        workshops_count=session.scalar(select(func.count()).select_from(Workshop)) or 0,
        issues_count=session.scalar(select(func.count()).select_from(PartIssue)) or 0,
        open_issues_count=session.scalar(
            select(func.count()).select_from(PartIssue).where(PartIssue.returned_at.is_(None))
        )
        or 0,
        total_units_available=session.scalar(select(func.coalesce(func.sum(Part.quantity_available), 0)))
        or 0,
    )


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(parts_router)
app.include_router(workshops_router)
app.include_router(issues_router)
app.include_router(staff_router)
