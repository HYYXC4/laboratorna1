# Склад автозапчастин — лабораторні роботи 4, 5, 6, 7 і 8

**Лабораторна 4.** Моделі даних, міграції Alembic і межі транзакції: схему
можна повністю відтворити однією командою `alembic upgrade head`
(PostgreSQL, JSONB), запити — у репозиторіях, межа транзакції — залежність
`get_db`, проблему N+1 прибрано через `selectinload`, гонку на лічильнику
запасу — атомарним `UPDATE ... WHERE quantity_available >= qty`.
Звіт: [`REPORT.md`](REPORT.md).

**Лабораторна 5.** API закрито так, щоб користувач бачив і змінював лише
своє: реєстрація з хешуванням пароля (PBKDF2), JWT access/refresh із
ротацією та відкликанням (logout), три ролі — замовник (`user`), комірник
(`employee`), адміністратор (`admin`). Усі робочі маршрути закриті ланцюгом
залежностей, група `/admin` — на рівні роутера, а заявки (`part_issues`)
перевіряють власника умовою `owner_id = :current_user` у самому SQL-запиті.
Звіт: [`REPORT_LAB5.md`](REPORT_LAB5.md).

Предметна область (варіант «Склад автозапчастин: деталь із залишком,
цех-замовник і видача»):

| Сутність | Зміст |
|---|---|
| `Part` (деталь) | каталожна позиція; лічильник доступних одиниць `quantity_available` |
| `Workshop` (цех-замовник) | підрозділ, який отримує деталі зі складу |
| `PartIssue` (заявка/видача) | власник `owner_id` (акаунт-замовник), `issued_at`, необов'язкова `returned_at` |
| `Account` (лабораторна 5) | email, хеш пароля, роль |

## Швидкий старт

### Варіант A: Windows + PowerShell (PostgreSQL у Docker)

Потрібні Python (запускний засіб `py`) і Docker Desktop. Усі команди —
у PowerShell, з папки проєкту:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

docker compose up -d db         # PostgreSQL 16; DATABASE_URL за замовчуванням уже підходить
docker compose ps               # стовпець STATUS має бути running (healthy)
python -m alembic upgrade head  # вся схема однією командою (міграції 0001–0003)
python -m app.seed              # 2000 рядків + демо-акаунти (див. нижче)
python -m uvicorn app.main:app --reload   # API: http://127.0.0.1:8000, документація: /docs
```

Зупинка: `Ctrl+C` для сервера, потім `docker compose down`.

Нюанси Windows:

- Якщо `Activate.ps1` блокує політика виконання (execution policy),
  один раз виконати:
  `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
  (підтвердити `Y`) — або працювати без активації, підставляючи
  `.\.venv\Scripts\python.exe` замість `python`.
- Якщо `python` відкриває Microsoft Store — Python не в PATH;
  використовуйте запускний засіб `py` (`py --version` має показати версію).
- Для коректного відображення українського тексту в старій консолі:
  `chcp 65001` перед запуском (у Windows Terminal / PowerShell 7 не потрібно).

SQLite замість Docker (на сесію PowerShell; у новому вікні задати знову,
зняти — `Remove-Item Env:DATABASE_URL`):

```powershell
$env:DATABASE_URL = "sqlite:///./autoparts.db"
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --reload
```

### Варіант B: Linux / macOS (PostgreSQL)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d db          # PostgreSQL 16, DATABASE_URL за замовчуванням підходить
alembic upgrade head             # вся схема однією командою
python -m app.seed               # 2000 рядків + демо-акаунти
uvicorn app.main:app --reload    # API на http://127.0.0.1:8000
```

### Демо-акаунти (лише локальна база після `python -m app.seed`)

| Email | Пароль | Роль |
|---|---|---|
| `admin@example.com` | `admin12345` | адміністратор |
| `storekeeper@example.com` | `store12345` | комірник (працівник) |
| `customer@example.com` | `user12345` | замовник (користувач) |

Вхід: `POST /auth/login` → токени; далі заголовок
`Authorization: Bearer <access_token>`.

## Перевірки

Ті самі команди в PowerShell і в bash (у PowerShell замість `alembic`
можна `python -m alembic`; ланцюжку `&&` замість нього — дві окремі команди):

```bash
python -m pytest -q                       # 97 тестів: API, міграції+alembic check, auth, Problem/v2, OpenAPI, критичний шлях (лаб. 8)
python scripts/demo_n1.py --limit 200     # N+1: наївно ~237 запитів проти сталих 3
python scripts/demo_race.py               # гонка: oversell наївно → 1 видача після виправлення
python scripts/export_openapi.py          # перегенерувати spec.json після змін у main.py/schemas.py (лаб. 7)
python scripts/openapi_tour.py            # прогін GET-операцій за spec.json із токеном (потрібні сервер + seed)
python -m pytest -q --cov=app --cov-branch --cov-report=term-missing   # звіт покриття по гілках (лаб. 8, див. REPORT_LAB8.md)
alembic history                            # ланцюг: 0001 -> 0002 -> 0003 -> 0004 (head)
alembic downgrade 0003_accounts_owner && alembic upgrade head       # перевірка міграції 0004 (parts.unit) на наявних рядках
```

## API

Публічні (без токена): `POST /auth/register`, `POST /auth/login`,
`POST /auth/refresh`. Решта — лише з access-токеном.

| Маршрут | Доступ | Опис |
|---|---|---|
| `POST /auth/register` | публічно | реєстрація замовника (роль завжди `user`, пароль хешується) |
| `POST /auth/login` | публічно | пара access+refresh токенів |
| `POST /auth/refresh` | refresh-токен | ротація: стара пара відкликається |
| `POST /auth/logout` | автентифікований | відкликає токени (204) |
| `GET /auth/me` | автентифікований | «хто я» |
| `GET /parts`, `GET /parts/{id}` | будь-яка роль | каталог деталей v1 (сумісно додано `unit`); заголовки `Deprecation`/`Sunset`, після Sunset — 410 |
| `GET /v2/parts`, `GET /v2/parts/{id}` | будь-яка роль | каталог v2: `quantity` та `unit` окремими полями (несумісна схема) |
| `GET /workshops`, `GET /workshops/{id}` | будь-яка роль | довідник цехів |
| `GET /issues` | замовник — лише свої (`owner_id = я`), персонал — усі | заявки з вкладеними деталлю та цехом |
| `GET /issues/{id}`, `PATCH /issues/{id}`, `DELETE /issues/{id}`, `POST /issues/{id}/return` | власник або персонал; чужа заявка → 404 | читання/зміна/видалення/повернення |
| `POST /issues` | автентифікований; замовник створює «на себе», персонал може вказати `owner_id` | атомарне списання запасу |
| `POST/PATCH/DELETE /admin/parts[/{id}]` | **admin** (рівень роутера) | номенклатура |
| `POST /admin/workshops` | **admin** | створення цеху |
| `GET/POST/PATCH /admin/users[/{id}]` | **admin** | акаунти та ролі |
| `GET /stats/summary` | employee, admin | зведення |

Фільтрів за ключами JSONB-колонки `parts.attributes` не існує: кожен
параметр відповідає окремій колонці (див. звіт лабораторної 4).

**Помилки (лабораторна 6):** усі — один формат Problem
(`application/problem+json`: `type`, `title`, `status`, `detail`,
`instance`, `request_id`; для 422 — `errors[]`, для 409 — видоспецифічні
поля). Каталог: 422 validation, 409 conflict (`insufficient-stock` /
`issue-already-completed` / `duplicate-resource`), 404, 401, 403, 410,
503 із `Retry-After`. Кожна відповідь має заголовок `X-Request-ID`
(генерується або echo клієнтського). Деталі — `REPORT_LAB6.md`.

**Документація (лабораторна 7):** Swagger UI — `/docs`, ReDoc — `/redoc`,
сирий JSON — `/openapi.json`; зафіксована копія — `spec.json` (тест на дрейф
падає, якщо API змінилося без її перегенерації). Кожна операція має
`operationId` за правилом `<група>_<дія>` (`auth_login`, `parts_list_v1`, …),
summary/description і реальні коди відповідей зі схемою `Problem`; кожна
вхідна схема має приклад, а ключові маршрути — набори названих прикладів.
Зі `spec.json` генерується клієнт: сусідня папка `acceptance-lab7/` —
чистий проєкт із згенерованим клієнтом і приймальним сценарієм варіанта
(логін комірника → пошук за артикулом → видача зі списанням → повернення).
Деталі — `REPORT_LAB7.md`.

## Структура

```
app/
  models.py          # SQLAlchemy 2.0: Part, Workshop, PartIssue, Account, RevokedToken
  security.py        # PBKDF2-хешування паролів і JWT (access/refresh, PyJWT)
  deps.py            # get_current_claims -> get_current_user -> require_role(...)
  errors.py          # лабораторна 6: Problem-каталог, фабрика problem(), ієрархія винятків,
                     #   4 обробники, RequestIdMiddleware (X-Request-ID)
  db.py              # get_db — межа транзакції як залежність (коміт/відкат)
  repositories/      # Part/Workshop/Issue/Account: запити, умова власника в SQL, без commit
  services.py        # IssueService (атомарність) і AuthService (токени, ротація, logout)
  schemas.py         # DTO Pydantic
  main.py            # FastAPI: auth / protected / admin / staff роутери
  seed.py            # 2000 рядків + демо-акаунти трьох ролей
alembic/versions/
  0001_initial_schema.py            # три таблиці + індекс + JSONB
  0002_add_part_condition.py        # NOT NULL-колонка на непорожній таблиці (backfill)
  0003_accounts_and_issue_owner.py  # accounts, revoked_tokens, part_issues.owner_id
  0004_add_part_unit.py             # parts.unit (обов'язкова, backfill 'шт') — сумісна зміна v1
scripts/demo_n1.py, scripts/demo_race.py
scripts/export_openapi.py, scripts/openapi_tour.py   # spec.json і прогін за специфікацією (лаб. 7)
spec.json            # зафіксована OpenAPI-специфікація (21 шлях, 26 операцій; тест на дрейф)
tests/               # pytest: API, обмеження, N+1, гонка, міграції, auth, помилки/v2, OpenAPI, критичний шлях/межі/cross (лаб. 8)
```
