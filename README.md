# Склад автозапчастин

Сутності: деталь (Part), майстерня-замовник (Workshop), видача деталі зі складу (Issue), а також постачальник і постачання.

## Встановлення

    uv sync

## Запуск

    uv run --env-file .env.example uvicorn app.main:app --port 8000

Контракт: [docs/api-contract.md](docs/api-contract.md). Заголовок `X-User`: `valera` або `admin`.
