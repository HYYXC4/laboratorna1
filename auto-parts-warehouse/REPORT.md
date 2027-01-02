# Лабораторна робота 4. Моделі даних, міграції Alembic і межі транзакції

**Предметна область:** склад автозапчастин — деталь із залишком на складі,
цех-замовник, видача деталі цеху з можливим поверненням.

**Мета роботи:** перевести сервіс на справжню базу даних так, щоб схему
можна було відтворити однією командою (`alembic upgrade head`), а доступ
до даних був винесений у репозиторії з межею транзакції в залежності.

**Стек:** Python · FastAPI · SQLAlchemy 2.0 (стиль `select()` + `Mapped`) ·
Alembic · PostgreSQL (JSONB). Для тестів використовується SQLite
(тип колонки — `JSON().with_variant(JSONB, "postgresql")`, тож на
PostgreSQL створюється справжній `jsonb`, на SQLite — `json`; batch-режим
Alembic дозволяє однакові міграції на обох БД).

---

## 1. Моделі даних

Три сутності (`app/models.py`):

| Сутність | Призначення | Ключові колонки |
|---|---|---|
| `Part` — деталь (каталожна позиція) | одиниця каталогу складу | `sku`, `name`, `category`, `manufacturer`, `condition`, **`quantity_available`** (лічильник доступних одиниць), `minimum_stock`, `unit_price`, `attributes` (JSONB) |
| `Workshop` — цех-замовник | підрозділ, що отримує деталі | `code`, `name`, `responsible_person`, `is_active` |
| `PartIssue` — видача | подія видачі/повернення | `part_id`, `workshop_id`, `quantity`, **`issued_at`**, необов'язкова **`returned_at`** (дата завершення; `NULL` = видача відкрита) |

### 1.1. Іменовані обмеження

Усі обмеження мають явні імена й однаково описані в моделях і міграціях:

| Обмеження | Таблиця | Правило |
|---|---|---|
| `uq_parts_sku` | parts | `sku` унікальний |
| `ck_parts_quantity_available_non_negative` | parts | `quantity_available >= 0` |
| `ck_parts_condition_valid` | parts | `condition IN ('new','used','refurbished')` |
| `ck_parts_minimum_stock_non_negative` | parts | `minimum_stock >= 0` |
| `ck_parts_unit_price_non_negative` | parts | `unit_price IS NULL OR unit_price >= 0` |
| `uq_workshops_code` | workshops | `code` унікальний |
| `ck_workshops_code_min_length` | workshops | `length(code) >= 2` |
| `fk_part_issues_part_id` | part_issues | FK → `parts.id`, `ON DELETE RESTRICT` |
| `fk_part_issues_workshop_id` | part_issues | FK → `workshops.id`, `ON DELETE RESTRICT` |
| `ck_part_issues_quantity_positive` | part_issues | `quantity > 0` |
| `ck_part_issues_return_after_issue` | part_issues | `returned_at IS NULL OR returned_at >= issued_at` |

### 1.2. Складений індекс (один)

Єдиний складений індекс проєкту:

```sql
CREATE INDEX ix_part_issues_part_id_issued_at
    ON part_issues (part_id, issued_at);
```

Він обслуговує типові запити історії видач: «усі видачі деталі X»,
«видачі деталі X за період» (`WHERE part_id = ? AND issued_at BETWEEN ...`),
сторінкування історії від найдавніших/найсвіжіших видач однієї деталі —
саме в порядку `(part_id, issued_at)`, тобто без окремої операції сортування.

### 1.3. JSONB-колонка (одна)

Єдина JSONB-колонка проєкту — `parts.attributes` (`NOT NULL DEFAULT '{}'`) —
для довільних атрибутів конкретної деталі, які не мають сталої структури
(у seed: `weight_kg`, `oem_cross_reference`, `warranty_months`, `supplier`).

**Жоден фільтр API не звертається до ключів цієї колонки.** Кожен параметр
відповідає окремій колонці таблиці:

| Endpoint | Параметр | Колонка | Оператор |
|---|---|---|---|
| `GET /parts` | `category` | `parts.category` | `=` |
| | `manufacturer` | `parts.manufacturer` | `=` |
| | `condition` | `parts.condition` | `=` |
| | `min_quantity` / `max_quantity` | `parts.quantity_available` | `>=` / `<=` |
| | `low_stock_only` | `parts.quantity_available` vs `parts.minimum_stock` | `<=` |
| | `search` | `parts.sku`, `parts.name` | `ILIKE %…%` |
| `GET /workshops` | `is_active` | `workshops.is_active` | `=` |
| | `search` | `workshops.code`, `.name`, `.responsible_person` | `ILIKE %…%` |
| `GET /issues` | `part_id` / `workshop_id` | `part_issues.part_id` / `.workshop_id` | `=` |
| | `status=open` / `returned` | `part_issues.returned_at` | `IS NULL` / `IS NOT NULL` |
| | `issued_from` / `issued_to` | `part_issues.issued_at` | `>=` / `<=` |

Текстовий тест `test_no_jsonb_filters_in_openapi` перевіряє, що в OpenAPI
жоден параметр не починається з `attributes`.

---

## 2. Міграції Alembic: ланцюг із двох кроків

```
<base> ── 0001_initial ──► 0002_add_part_condition (head)
            три таблиці        + parts.condition NOT NULL
```

* **0001_initial** створює `parts`, `workshops`, `part_issues` з усіма
  іменованими обмеженнями, JSONB-колонкою та складеним індексом.
* **0002_add_part_condition** додає обов'язкову колонку `parts.condition`
  до таблиці, у якій уже можуть бути рядки. Коректний порядок дій:

  1. `ADD COLUMN condition VARCHAR(20)` — як **nullable**;
  2. додати іменоване обмеження `ck_parts_condition_valid`
     (NULL значення умову `IN (...)` не порушує, тому крок безпечний
     на непорожній таблиці);
  3. **backfill**: `UPDATE parts SET condition = 'new' WHERE condition IS NULL`;
  4. `ALTER COLUMN condition SET NOT NULL` + серверне значення за замовчуванням `'new'`.

  Пряме `ADD COLUMN ... NOT NULL` без значення на непорожній таблиці
  PostgreSQL відхилить, а неявний backfill через `DEFAULT` приховує
  семантику й витрати; явна послідовність вище працює на будь-якому
  обсязі наявних даних і на PostgreSQL, і на SQLite (batch-режим).

`alembic check` після застосування head повідомляє
**«No new upgrade operations detected»** — моделі та міграції не розходяться.

### Перевірка міграції 0002 на наявних рядках (PostgreSQL 17)

```sql
-- після upgrade до 0001 вставлено рядок OLD-PG-1, потім upgrade head:
SELECT sku, condition, attributes, jsonb_typeof(attributes) FROM parts;
--  OLD-PG-1 | new | {"weight_kg": 2.5} | object

SELECT column_name, data_type, is_nullable FROM information_schema.columns
WHERE table_name='parts' AND column_name IN ('condition','attributes');
--  attributes | jsonb                | NO
--  condition  | character varying(20)| NO
```

Downgrade до `0001_initial` прибирає колонку та обмеження, повторний
`upgrade head` знову проходить на тих самих рядках (покрито тестом
`test_migration_chain_with_existing_rows`, який виконує повний цикл
upgrade → insert → upgrade → downgrade → upgrade на SQLite,
а на PostgreSQL цикл перевірено вручну командами вище).

---

## 3. Шар доступу до даних і межа транзакції

* **Репозиторії** (`app/repositories/`: `PartRepository`,
  `WorkshopRepository`, `IssueRepository`) містять усі SQL-запити.
  Вони отримують `Session` у конструкторі, виконують операції та `flush()`
  (перевірки обмежень відбуваються одразу), але **ніколи не роблять commit**.
* **Межа транзакції — залежність** `get_db` (`app/db.py`): відкриває сесію
  на запит, комітить за відсутності винятків і відкочує при будь-якій
  помилці. Для скриптів той самий контракт дає `session_scope()`.
* **Сервісний шар** (`IssueService.issue_part` / `return_part`) реалізовує
  бізнес-операції списання/повернення в межах транзакції, яку відкрила
  залежність; помилки сервісу мапляться в HTTP 404/409/422.

---

## 4. Наповнення бази: 2000 рядків

`python -m app.seed` (детерміновано, `random` із фіксованим зерном 42)
створює рівно **2000 рядків**: 400 деталей + 100 цехів + 1500 видач
(~40 % видач повернуто). Кількості узгоджені з лічильником: неповернута
видача зменшує `quantity_available` відповідної деталі, повернута — ні,
тому залишок жодної деталі не стає від'ємним. Повторний запуск без
`--reset` даних не дублює.

Фактичний контрольний зріз на PostgreSQL після seed:

```
GET /stats/summary →
{ "parts_count": 400, "workshops_count": 100, "issues_count": 1500,
  "open_issues_count": 911, "total_units_available": 29985 }
```

---

## 5. Проблема N+1: відтворення і усунення

Список видач містить вкладені сутності (деталь і цех на кожну видачу).
Наївна реалізація завантажує їх ліниво в циклі — по одному додатковому
SELECT на кожен новий рядок деталі/цеху:

```python
issues = session.scalars(select(PartIssue).limit(n))
for i in issues:
    _ = (i.part.sku, i.workshop.code)   # lazy load: окремий запит на рядок
```

Виправлення — `selectinload` у репозиторії: стало 3 запити
(видачі; деталі за списком id; цехи за списком id) незалежно від кількості
рядків. Вимірювання — лічильник SELECT через подію `before_cursor_execute`
(`scripts/demo_n1.py`, PostgreSQL):

| Рядків N | Наївно (lazy load) | Репозиторій (`selectinload`) |
|---:|---:|---:|
| 50 | 86 | **3** |
| 200 | 237 | **3** |

(На seed-даних наївний підхід трохи дешевший за теоретичні `1 + 2N`, бо
identity map сесії дедуплікує повторні деталі/цехи, але зростання все
одно лінійне й необмежене; у тесті з 20 попарно різними деталями/цехами
наївно рівно `1 + 2×20 = 41` запит проти сталих 3 — `test_repository_list_query_count_is_constant`.)

---

## 6. Гонка на лічильнику: відтворення і виправлення

Сценарій (`scripts/demo_race.py`): на складі **1 одиниця** деталі, два
паралельні потоки одночасно видають по 1 одиниці двом цехам.

**Наївна реалізація** (read–modify–write у Python) втрачає оновлення:
обидва потоки читають `quantity_available == 1`, після паузи обидва
списують одиницю й створюють видачу — oversell:

```
[НАЇВНА реалізація (read-modify-write)]
  потік: видачу створено
  потік: видачу створено
  підсумок: видач створено=2, залишок=0      ← видано 2 з наявної 1
```

**Виправлення** (`IssueService.issue_part`): лічильник не читається
у Python; списання — один атомарний стейтмент, умова «вистачає запасу»
перевіряється базою в момент оновлення рядка:

```sql
UPDATE parts
   SET quantity_available = quantity_available - :qty
 WHERE id = :id AND quantity_available >= :qty
```

Рівно один конкурент отримує `rowcount = 1`; решта — `0` → `InsufficientStockError`
(на рівні API — 409 Conflict), запас не йде в мінус і зайвої видачі немає:

```
[ВИПРАВЛЕНА реалізація (IssueService)]
  потік: видачу створено
  потік: відмовлено: InsufficientStockError
  підсумок: видач створено=1, залишок=0      ← коректно
```

Така форма (на відміну від ручного `SELECT … FOR UPDATE`) не залежить
від політики ізоляції читання й працює між паралельними транзакціями
різних процесів. Повернення симетричне: видача атомарно переводиться
зі стану `returned_at IS NULL` у повернуту (`WHERE returned_at IS NULL`) —
тому двічі повернути одну видачу й нарахувати запас двічі неможливо,
і лише після цього в тій самій транзакції збільшується лічильник деталі.

---

## 7. Верифікація

* `python -m pytest -q` — **15 passed**: CRUD і переходи запасів через API,
  фільтри-колонки, відсутність JSONB-фільтрів, іменовані CHECK/UNIQUE,
  стала кількість запитів репозиторію (анти-N+1), паралельна видача
  останньої одиниці (рівно один успіх), повний цикл міграцій із наявним
  рядком (upgrade → insert → upgrade → downgrade → upgrade).
* На PostgreSQL 17 додатково перевірено: обидві міграції вгору/вниз,
  backfill на живому рядку, тип `jsonb`, `NOT NULL` у `information_schema`,
  перелік іменованих обмежень і єдиний складений індекс у `pg_indexes`,
  seed на 2000 рядків, обидва демо-скрипти, живий API через uvicorn
  (створення деталі/цеху → видача: запас 3→1 → повернення: запас 1→3 →
  надмірна видача: 409).
* Схема відтворюється однією командою:

```bash
docker compose up -d db
alembic upgrade head
python -m app.seed
```

---

## 8. Структура репозиторію

```
app/models.py                 SQLAlchemy-моделі: іменовані обмеження,
                              1 складений індекс, 1 JSONB-колонка
app/db.py                     рушій і межа транзакції (get_db / session_scope)
app/repositories/             PartRepository, WorkshopRepository, IssueRepository
app/services.py               IssueService: атомарне списання/повернення
app/schemas.py                DTO (Pydantic)
app/main.py                   FastAPI: /parts, /workshops, /issues, /stats/summary
app/seed.py                   2000 рядків (400 + 100 + 1500), --reset
alembic/versions/0001_*.py    початкова схема
alembic/versions/0002_*.py    parts.condition NOT NULL (nullable → backfill → NOT NULL)
scripts/demo_n1.py            відтворення та виправлення N+1 (лічильник запитів)
scripts/demo_race.py          відтворення та виправлення гонки на лічильнику
tests/                        15 тестів: API, обмеження, N+1, гонка, міграції
docker-compose.yml            PostgreSQL 16 для локального запуску
```
