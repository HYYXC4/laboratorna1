# Склад автозапчастин — лабораторна робота 4

**Моделі даних, міграції Alembic і межі транзакції.** Сервіс переведено зі
«схема в голові застосунку» на справжню базу даних PostgreSQL (JSONB),
схему якої можна повністю відтворити однією командою `alembic upgrade head`.

Предметна область (варіант «Склад автозапчастин: деталь із залишком,
цех-замовник і видача»):

| Сутність | Зміст |
|---|---|
| `Part` (деталь) | каталожна позиція; лічильник доступних одиниць `quantity_available` |
| `Workshop` (цех-замовник) | підрозділ, який отримує деталі зі складу |
| `PartIssue` (видача) | подія видачі: `issued_at` і необов'язкова `returned_at` (повернення) |

Повний опис рішень, обмежень, міграцій, N+1 і гонки на лічильнику —
у [`REPORT.md`](REPORT.md) (звіт до здачі роботи).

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
python -m alembic upgrade head  # вся схема однією командою
python -m app.seed              # 2000 рядків: 400 деталей + 100 цехів + 1500 видач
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
python -m app.seed               # 2000 рядків: 400 деталей + 100 цехів + 1500 видач
uvicorn app.main:app --reload    # API на http://127.0.0.1:8000
```

### Варіант C: SQLite (бе�ічильники таблиць і сумарний запас |

Фільтрів за ключами JSONB-колонки `parts.attributes` не існує: кожен
параметр відповідає окремій колонці (див. таблицю в `REPORT.md`).

## Структура

```
app/
  models.py          # SQLAlchemy 2.0: іменовані обмеження, 1 складений індекс, 1 JSONB
  db.py              # get_db — межа транзакції як залежність (коміт/відкат)
  repositories/      # шар доступу до даних (без commit; selectinload проти N+1)
  services.py        # IssueService: атомарне списання/повернення лічильника
  schemas.py         # DTO Pydantic
  main.py            # FastAPI endpoints
  seed.py            # детерміноване наповнення: рівно 2000 рядків
alembic/
  versions/0001_initial_schema.py        # три таблиці + індекс + JSONB
  versions/0002_add_part_condition.py    # NOT NULL-колонка на непорожній таблиці (backfill)
scripts/demo_n1.py, scripts/demo_race.py
tests/               # pytest: API, CHECK/UNIQUE, N+1, гонка, ланцюг міграцій
```
�и; фільтри: `is_active`, `search` (code/name/responsible_person) |
| `GET /issues` | видачі з вкладеними деталлю та цехом; фільтри за колонками: `part_id`, `workshop_id`, `status=open\|returned`, `issued_from`, `issued_to` |
| `POST /issues` | видача: атомарно списує запас (не вистачає → 409) |
| `POST /issues/{id}/return` | повернення: повертає запас (повторне повернення → 409) |
| `GET /stats/summary` | лічильники таблиць і сумарний запас |

Фільтрів за ключами JSONB-колонки `parts.attributes` не існує: кожен
параметр відповідає окремій колонці (див. таблицю в `REPORT.md`).

## Структура

```
app/
  models.py          # SQLAlchemy 2.0: іменовані обмеження, 1 складений індекс, 1 JSONB
  db.py              # get_db — межа транзакції як залежність (коміт/відкат)
  repositories/      # шар доступу до даних (без commit; selectinload проти N+1)
  services.py        # IssueService: атомарне списання/повернення лічильника
  schemas.py         # DTO Pydantic
  main.py            # FastAPI endpoints
  seed.py            # детерміноване наповнення: рівно 2000 рядків
alembic/
  versions/0001_initial_schema.py        # три таблиці + індекс + JSONB
  versions/0002_add_part_condition.py    # NOT NULL-колонка на непорожній таблиці (backfill)
scripts/demo_n1.py, scripts/demo_race.py
tests/               # pytest: API, CHECK/UNIQUE, N+1, гонка, ланцюг міграцій
```
