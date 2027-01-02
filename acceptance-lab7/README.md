# Приймальний сценарій лабораторної 7 (чистий проєкт)

Ця папка — **чистий проєкт** без коду основного застосунку. У ній лежить
клієнт, згенерований `openapi-python-client` із зафіксованої `spec.json`
основного проєкту (лабораторна 7), і сценарій варіанта 2, виконаний цим
клієнтом.

## Склад

- `generated_client/` — згенерований клієнт (API-функції за operationId:
  `auth_login`, `parts_list_v1`, `issues_create`, …; attrs-моделі схем).
- `acceptance_scenario.py` — сценарій: вхід комірника → пошук деталі за
  артикулом (SKU) → оформлення видачі зі складу → перевірка списання
  залишку у v2 → повернення на склад.
- `requirements.txt` — лише рантайм клієнта (`httpx2`, `attrs`).

## Запуск

1. В основному проєкті (`auto-parts-warehouse/`): підняти базу, прогнати
   міграції та сід, запустити сервер:
   ```powershell
   python -m alembic upgrade head
   python -m app.seed
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. Тут, у чистому проєкті:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python acceptance_scenario.py
   ```
   Або без активації: `.\.venv\Scripts\python.exe acceptance_scenario.py --base-url http://127.0.0.1:8000`

Очікуваний фінал: кроки `[1]`–`[5]` зі статусом OK і рядок `ACCEPTANCE OK`.
