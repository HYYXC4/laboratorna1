# Збирає report_lab03.md з реальними відповідями сервера
import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import httpx

ENV = {**os.environ, "APP_NAME": "Auto parts warehouse", "PYTHONUTF8": "1"}
REPO = "https://github.com/HYYXC4/laboratorna1"


def show(response: httpx.Response) -> str:
    request = response.request
    lines = [f"> {request.method} {request.url.raw_path.decode()}"]
    if request.content:
        lines.append("> " + request.content.decode("utf-8"))
    lines.append(f"HTTP {response.status_code} {response.reason_phrase}")
    for name in ("location", "content-length"):
        if name in response.headers:
            lines.append(f"{name}: {response.headers[name]}")
    if response.content:
        lines.append(response.text)
    return "```\n" + "\n".join(lines) + "\n```"


def pytest_output(*args: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *args],
        capture_output=True, encoding="utf-8", errors="replace", env=ENV,
    )
    return "```\n" + result.stdout[-1500:].strip() + "\n```"


server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8010"], env=ENV)
try:
    with httpx.Client(base_url="http://127.0.0.1:8010", trust_env=False) as client:
        for _ in range(100):
            try:
                client.get("/health")
                break
            except httpx.ConnectError:
                time.sleep(0.2)
        user, admin = {"X-User": "valera"}, {"X-User": "admin"}
        part = {"sku": "BRK-1042", "name": "Гальмівні колодки", "price": 850, "quantity": 4}
        created = client.post("/api/v1/parts", json=part, headers=user)
        created.raise_for_status()
        duplicate = client.post("/api/v1/parts", json=part, headers=user)
        bad_limit = client.get("/api/v1/parts?limit=0")
        bad_sort = client.get("/api/v1/parts?sort=password")
        deleted = client.delete(created.headers["location"], headers=admin)
        again = client.delete(created.headers["location"], headers=admin)
        spec = client.get("/openapi.json").json()
finally:
    server.terminate()
    server.wait()

Path("docs/openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

actual = {}
for path, operations in spec["paths"].items():
    for method, operation in operations.items():
        actual[(method.upper(), path)] = set(operation["responses"])
contract = Path("docs/api-contract.md").read_text(encoding="utf-8")
expected = {}
for line in contract.splitlines():
    if line.startswith("| /"):
        cells = [c.strip() for c in line.strip("|").split("|")]
        codes = {cells[4]} | {c.strip() for c in cells[5].split(",") if c.strip() != "-"}
        expected[(cells[1], cells[0])] = codes
differences = [
    f"{method} {path}: таблиця {sorted(expected.get((method, path), []))}, схема {sorted(actual.get((method, path), []))}"
    for method, path in sorted(set(actual) | set(expected))
    if actual.get((method, path)) != expected.get((method, path))
]
pairs = "\n".join(f"{m:6} {p:40} {','.join(sorted(c))}" for (m, p), c in sorted(actual.items(), key=lambda i: i[0][1]))
result = "\n".join(differences) if differences else "Розбіжностей із таблицею немає."

report = f"""# Звіт. Лабораторна робота 3. Проєктування ресурсів, методів і кодів стану

Виконав: ____
Предметна область: склад автозапчастин.

- Гілка: {REPO}/tree/lab-03-api-design
- Коміт з узгодженими таблицею та реалізацією: ____

{contract}

## Звірка схеми з таблицею
```
{pairs}
```
{result}

Маршрути /sync, /async, /hash з першої роботи вимірювальні, тому приховані зі схеми.

## Протокол перевірок
### Створення
{show(created)}
### Дублікат
{show(duplicate)}
### limit=0
{show(bad_limit)}
### Чуже значення sort
{show(bad_sort)}
### Видалення та повторне видалення
{show(deleted)}
{show(again)}

## Тести
Ідемпотентність:
{pytest_output("tests/test_idempotency.py")}
Усі тести:
{pytest_output()}

## Проєктні рішення
**Пагінація: зсув (limit/offset).** Очікуваний розмір складу до кількох тисяч деталей, тому великий OFFSET не є проблемою, а зсув дає total і номери сторінок. Курсор потрібен для значно більших колекцій.

**Повторний POST: заголовок Idempotency-Key.** Ідентифікатор видачі призначає сервер, тому PUT з ідентифікатором клієнта не підійшов. Сховище поки в пам'яті: унікальність ключа забезпечує словник, а між перевіркою і записом немає await. Це працює лише в одному воркері; унікальний індекс з'явиться разом із базою даних.

**Чужий ресурс: 403.** Читання видач відкрите всім, тому приховувати їх існування кодом 404 немає сенсу. Обробник: close_issue.
"""
Path("report_lab03.md").write_text(report, encoding="utf-8")
print("OK" if not differences else result)
