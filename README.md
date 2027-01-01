# Склад автозапчастин

Сутності:

- **Part** (деталь): id, sku, name, price, quantity, min_stock, max_stock
- **Supplier** (постачальник): id, name, phone
- **Delivery** (постачання): id, part_id, supplier_id, quantity, unit_price, ordered_on, delivered_on

## Встановлення

    uv sync

## Запуск

    uv run --env-file .env.example uvicorn app.main:app --port 8000

Документація: http://127.0.0.1:8000/docs. Заголовок `X-User`: `valera` (комірник) або `admin`.
