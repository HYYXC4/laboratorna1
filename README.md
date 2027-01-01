# lab01: Склад автозапчастин

Предметна область: склад автозапчастин. Сутності:

- **Part** (деталь): id, sku, name, quantity, price
- **Mechanic** (механік): id, full_name, phone, specialization
- **PartIssue** (видача деталі в ремонт): id, part_id, mechanic_id, quantity, issued_at, returned_at

Зв'язки: одна деталь і один механік можуть мати багато видач; кожна видача пов'язує одну деталь з одним механіком.

## Встановлення

    uv sync

## Запуск

    uv run uvicorn app.main:app --port 8000
