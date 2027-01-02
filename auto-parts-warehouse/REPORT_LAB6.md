# Лабораторна робота 6. Єдиний формат помилки та сумісна зміна контракту

Сервіс складу автозапчастин. Попередні лабораторні: 4 (схема БД, репозиторії,
N+1, гонка залишку), 5 (акаунти, JWT, ролі, власник заяви в SQL). Ця лабораторна
робить помилки передбачуваними (один формат Problem) і показує, як міняти API,
не ламаючи клієнтів: сумісна зміна у v1, несумісна — тільки в новій v2, із
планом виведення v1.

## 1. Єдиний формат: Problem Details (RFC 9457)

Усі відповіді-помилки мають `Content-Type: application/problem+json` і тіло:

```json
{
  "type": "https://api.auto-parts-warehouse.example/problems/insufficient-stock",
  "title": "Недостатньо одиниць на складі",
  "status": 409,
  "detail": "Не вистачає одиниць деталі id=401 на складі",
  "instance": "/issues",
  "request_id": "5f2c914265ae41308f3b344d011b08a9",
  "part_id": 401,
  "requested_quantity": 5,
  "available_quantity": 1
}
```

Поля: `type` (стабільний URI виду помилки з каталогу), `title` (короткий
опис виду), `status`, `detail` (людський опис саме цього випадку),
`instance` (шлях запиту), `request_id` (ідентифікатор випадку — див. §4).
Далі йдуть видоспецифічні поля (для 409 — свої в кожного підтипу, §3).
У тілі **ніколи** немає traceback, SQL чи введених значень: валідатор не
повертає `input`, тож паролі й персональні дані не «світяться» у відповіді.

Реалізація — у `app/errors.py`:

* модель `Problem` (Pydantic, `extra="allow"` — для видоспецифічних полів);
* фабрика `problem(...)` — єдиний шлях складання тіла помилки;
* ієрархія винятків: `AppError` → `ValidationProblemError`, `NotFoundError`,
  `UnauthorizedError`, `ForbiddenError`, `ConflictError` →
  (`InsufficientStockError`, `IssueAlreadyCompletedError`,
  `DuplicateResourceError`), `GoneError`, `ServiceUnavailableError`;
* чотири зареєстровані обробники: доменні `AppError`, валідація FastAPI
  (`RequestValidationError` → 422 із полем `errors`), `HTTPException`
  (зокрема невідомі маршрути → той самий Problem) і `SQLAlchemyError` →
  503 із заголовком `Retry-After` (БД недоступна — це не 500 і не витік SQL).

Сервіси й залежності доступу більше не кидають «голі» `HTTPException`:
`IssueService`, `AuthService`, `require_role` тощо кидають доменні винятки,
а формат збирає один обробник. Старі імена класів помилок лабораторних 4–5
лишені як сумісні синоніми (`AlreadyReturnedError`, `EmailAlreadyRegisteredError`).

## 2. Каталог помилок (7 категорій)

| Категорія | Статус | `type` (суфікс) | Джерело |
|---|---|---|---|
| validation | 422 | `validation-error` | Невалідні вхідні дані: `{field, message, code}` у `errors[]`, значення полів не повертаються |
| conflict | 409 | `insufficient-stock` | Деталі немає на залишку в потрібній кількості |
| conflict | 409 | `issue-already-completed` | Операція за вже поверненою (виконаною) заявкою |
| conflict | 409 | `duplicate-resource` | Дубль унікального поля (`sku`, `code`, `email`) |
| conflict | 409 | `conflict` | Інші порушення цілісності (RESTRICT тощо) |
| not-found | 404 | `not-found` | Об'єкт відсутній або чужий замовнику |
| unauthorized | 401 | `unauthorized` | Токен відсутній / недійсний / відкликаний |
| forbidden | 403 | `forbidden` | Роль не дозволена маршрутом |
| gone | 410 | `gone` | v1 після дати Sunset |
| service-unavailable | 503 | `service-unavailable` | БД/залежність недоступна; `Retry-After: 5` |

Три джерела помилок розділено кодами саме так: **422** — запит недійсний
(вхідні дані, дата повернення раніше за видачу, деактивація власного
акаунта); **409** — конфлікт стану ресурсу (залишок, виконана заявка,
дублі); **503** — інфраструктура (`SQLAlchemyError`, явний
`ServiceUnavailableError` із `Retry-After`). Зауважте: чужа заявка для
замовника — як і раніше, 404, а не 403 (не розкриваємо існування).

## 3. Два види 409 із власними полями (варіант 2)

* `InsufficientStockError` — `part_id`, `requested_quantity`,
  `available_quantity`. Виникає з атомарного списання лабораторної 4, коли
  БД відмовила в UPDATE через залишок.
* `IssueAlreadyCompletedError` — `issue_id`, `returned_at`, `owner_id`.
  Виникає при повторному поверненні завершеної заявки.

Плюс третій вид для повноти каталогу: `DuplicateResourceError` —
`resource`, `field`, `value` (дублі `sku`/`code`/`email`).

## 4. Middleware з ідентифікатором випадку

`RequestIdMiddleware` (чистих ASGI): бере `X-Request-ID` клієнта або
генерує свій, кладе в `request.state.request_id` (звідти значення потрапляє
у поле `request_id` кожного Problem) і повертає в однойменному заголовку
відповіді — і для успішних, і для помилкових. За ним легко знайти запит у
логах за одним значенням.

## 5. Сумісна зміна у v1: поле `unit`

Деталі отримали одиницю виміру — колонку `parts.unit` (NOT NULL, CHECK на
`шт|кг|л|м|компл`, серверний дефолт `шт`). Міграція `0004_part_unit` йде
безпечним шляхом для непорожньої таблиці: додати nullable → CHECK →
backfill наявних рядків у `шт` → NOT NULL + default. Downgrade прибирає
констрейнт і колонку.

Для клієнтів v1 це сумісна зміна:

* усі наявні поля (`quantity_available` тощо) лишилися, значення не змінилися;
* додалося опційне поле `unit` у відповідях і у вхідних DTO — старий клієнт,
  що не шле `unit`, отримує дефолт `шт`;
* тест `test_v1_part_has_unit_and_keeps_all_v1_fields` фіксує обидва боки,
  а `test_old_v1_client_payload_without_unit_still_works` — зворотну сумісність.

## 6. Несумісна зміна — тільки у v2

`GET /v2/parts` і `GET /v2/parts/{id}` віддають `PartV2Out`, де кількість та
одиниця — **окремі поля** `quantity` і `unit` замість v1 `quantity_available`.
Схема v2 навмисно несумісна зі схемою v1 (немає `quantity_available`):
старий парсер v1 не зрозуміє v2 і навпаки — саме тому це новий URI, а не
тиха зміна в тому самому місці. Тест
`test_v2_schema_is_incompatible_split_quantity_and_unit` перевіряє і
розділення полів, і відсутність старого поля.

## 7. План виведення v1: Deprecation, Sunset, 410

Відповіді v1-ресурсу `Part` (`GET /parts`, `GET /parts/{id}`, адмінські
записи номенклатури) несуть заголовки:

```
Deprecation: Sat, 02 Jan 2027 00:00:00 GMT
Sunset:      Sun, 02 Jan 2028 00:00:00 GMT
Link:        </v2/parts>; rel="successor-version"
```

Дати налаштовуються змінними оточення `PARTS_V1_DEPRECATION_DATE` /
`PARTS_V1_SUNSET_DATE` (дефолти в `app/config.py`). Після Sunset v1-читання
відповідає **410 Gone** Problem-заглушкою з полями `successor_version` і
`sunset` — клієнт дізнається, куди переїжджати, з тієї самої помилки.
Адмінське керування номенклатурою лишається доступним (v2 поки що
read-only), але теж анонсує Deprecation/Sunset.

## 8. Тести (54 пройшло; нових — 21, із них ≥6 на шляху помилок)

Файл `tests/test_errors_v2.py` (21 тест). Шість обов'язкових сценаріїв
шляху помилки:

1. `test_problem_content_type_and_type_are_stable` — content type
   `application/problem+json`, стабільні `type`/`status`/`title`,
   `instance`, `request_id` (подвійно — тіло + заголовок);
2. там само — поле `type` певного виду;
3. `test_problem_body_has_no_traceback_or_stack` — у тілі немає traceback,
   шляхів до модулів і SQL; окремо — відсутність введених значень
   (`test_validation_error_does_not_echo_submitted_values`);
4. `test_validation_problem_has_errors_array` — поле `errors[]` із
   `{field, message, code}`;
5. `test_service_unavailable_sets_retry_after` — 503 і `Retry-After: 5`;
6. `test_v2_schema_is_incompatible_split_quantity_and_unit` — несумісна
   схема v2.

Решта: echo `X-Request-ID`, обидва види 409 із власними полями, дубль
email як 409, 422 на `quantity=0`, сумісність v1 (обидва боки),
Deprecation/Sunset заголовки, 410 після Sunset (через env-підміну дати),
каталог 6–8 видів, фабрика `problem` та ієрархія, `/health`, OpenAPI-схеми
v2. Попередні 33 тести (лабораторні 4–5) проходять без змін семантики:
статуси й поведінка ті самі, змінився лише формат тіла помилок.

## 9. Перевірка на PostgreSQL і SQLite

* PostgreSQL 17.12: на наявній базі лабораторної 5 (401 деталь, версія
  `0003`) `alembic upgrade head` додав `unit` усім рядкам (`шт`, NOT NULL,
  default `'шт'`), `downgrade 0003` прибрав колонку, повторний upgrade
  повернув її; `alembic check` — чисто. На чистій базі ланцюг 0001→0004,
  сід: 400 деталей / 100 цехів / 1500 видач / 12 акаунтів, усі `unit`
  заповнені.
* Живий uvicorn: `GET /parts` — 200 із `unit`, `Deprecation`, `Sunset`,
  `Link`, `X-Request-ID`; `GET /v2/parts` — `quantity`/`unit` окремо;
  `GET /parts/999999` — 404 `application/problem+json` із
  `request_id="smoke-42"` (echo клієнтського заголовка); списання понад
  залишок — 409 `insufficient-stock` із власними полями; погана реєстрація —
  422 з `errors[]` і без пароля в тілі.
* SQLite: повний pytest (міграції включно) — 54 passed.

## 10. Відтворення

```bash
python -m pytest -q        # 54 тести, 1 нешкідливе попередження Starlette/httpx
python -m alembic history  # 0001 -> 0002 -> 0003 -> 0004 (head)
```

На Windows — ті самі команди під PowerShell (див. README). Щоб побачити
410 у дії: `$env:PARTS_V1_SUNSET_DATE = "2000-01-01T00:00:00+00:00"`,
перезапустити застосунок і смикнути `GET /parts` з токеном.
