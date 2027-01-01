# Збирає report_lab02.md з реальними відповідями сервера та виводом pytest
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ENV = {**os.environ, "APP_NAME": "Auto parts warehouse", "PYTHONUTF8": "1"}
BASE = "http://127.0.0.1:8010"
REPO = "https://github.com/HYYXC4/laboratorna1"
PART = {"sku": "BRK-1042", "name": "Гальмівні колодки", "price": 850, "quantity": 4}


def show(response: httpx.Response) -> str:
    sent = response.request.content.decode("utf-8")
    lines = [f"> {response.request.method} {response.request.url.path}", f"> {sent}", ""]
    lines.append(f"HTTP {response.status_code} {response.reason_phrase}")
    if "location" in response.headers:
        lines.append(f"Location: {response.headers['location']}")
    lines.append(json.dumps(response.json(), ensure_ascii=False, indent=2))
    return "```\n" + "\n".join(lines) + "\n```"


def pytest_output(*args: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *args],
        capture_output=True, encoding="utf-8", errors="replace", env=ENV,
    )
    return "```\n" + result.stdout[-1500:].strip() + "\n```"


server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8010"], env=ENV)
try:
    with httpx.Client(base_url=BASE, headers={"X-User": "valera"}, trust_env=False) as client:
        for _ in range(100):
            try:
                client.get("/health")
                break
            except httpx.ConnectError:
                time.sleep(0.2)
        created = client.post("/api/v1/parts", json=PART)
        created.raise_for_status()
        bad = client.post("/api/v1/parts", json={"sku": "!", "name": "", "price": -1, "color": "red"})
        patched = client.patch(created.headers["location"], json={"price": 900})
        spec = client.get("/openapi.json").json()
finally:
    server.terminate()
    server.wait()

Path("docs").mkdir(exist_ok=True)
Path("docs/openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

all_tests = pytest_output()
clean = pytest_output("tests/test_layers.py")
service = Path("app/services/part.py")
original = service.read_bytes()
try:
    service.write_bytes(original + b"\nfrom fastapi import HTTPException\n")
    broken = pytest_output("tests/test_layers.py")
finally:
    service.write_bytes(original)

schemas = Path("app/schemas/part.py").read_text(encoding="utf-8")
deps = Path("app/api/deps.py").read_text(encoding="utf-8")

report = f"""# Звіт. Лабораторна робота 2. Маршрути, схеми Pydantic і механізм залежностей

Виконав: ____
Варіант 1. Предметна область: склад автозапчастин.

- Гілка: {REPO}/tree/lab-02
- Запит на злиття: ____

## Сутності та маршрути
Сутності: деталь (Part), постачальник (Supplier), постачання (Delivery).

- GET /api/v1/parts, 200, вхід: q, limit, offset; вихід: list[PartPublic]
- GET /api/v1/parts/{{part_id}}, 200, вихід: PartPublic
- POST /api/v1/parts, 201, вхід: PartCreate; вихід: PartPublic
- PATCH /api/v1/parts/{{part_id}}, 200, вхід: PartUpdate; вихід: PartPublic
- DELETE /api/v1/parts/{{part_id}}, 204, тільки admin, без тіла
- GET /api/v1/suppliers, 200, вихід: list[SupplierPublic]
- POST /api/v1/suppliers, 201, вхід: SupplierCreate; вихід: SupplierPublic
- GET /api/v1/deliveries, 200, вихід: list[DeliveryPublic]
- POST /api/v1/deliveries, 201, вхід: DeliveryCreate; вихід: DeliveryPublic
- GET /health, 200, вихід: Health

## Схеми головної сутності
```python
{schemas}```

## Спільні залежності (app/api/deps.py)
```python
{deps}```

## Обробник до і після введення залежностей
До (4 обов'язки: перевірка заголовка, доступ до сховища, перевірка артикула, відповідь):
```python
async def create_part(data: PartCreate, x_user: str | None = Header(None)) -> PartPublic:
    if x_user not in STORE.users:
        raise HTTPException(401)
    if any(p.sku == data.sku for p in STORE.parts.values()):
        raise HTTPException(409)
    ...
```
Після (2 обов'язки: виклик сервісу та формування HTTP-відповіді):
```python
async def create_part(data: PartCreate, service: Parts, user: CurrentUser, ...) -> PartPublic:
    part = service.create(data, user.login)
```

## Протоколи перевірки
### Створення
{show(created)}
### Порушення меж
{show(bad)}
### Часткове оновлення
{show(patched)}

## Тести
{all_tests}
Тест шарів на коректному коді:
{clean}
Після навмисного порушення (імпорт fastapi у сервісі):
{broken}

## Висновки
Перевірки типів, довжин, меж, зайвих полів і узгодженості дат перейшли з обробників у схеми.
Перевірка користувача, прав і параметрів сторінки перейшла в залежності.
Правила, яким потрібне сховище (унікальний артикул, наявність постачань), залишились у сервісах і дають 409.
Найбільше труднощів: ____
"""
Path("report_lab02.md").write_text(report, encoding="utf-8")
print("OK: report_lab02.md, docs/openapi.json")
