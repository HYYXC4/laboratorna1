"""Прогін генератора запитів за специфікацією (лабораторна 7).

Бере перелік GET-операцій із зафіксованої `spec.json`, логіниться
комірником (за замовчуванням демо-акаунт із seed), підставляє реальні id
із заповненої бази та виконує кожен запит. Очікувані коди: 200 усюди,
крім admin-маршруту для токена комірника — 403.

Вимоги: сервер запущено, базу заповнено (`python -m app.seed`).
Використання:
    python scripts/openapi_tour.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

SPEC_PATH = Path(__file__).resolve().parent.parent / "spec.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", default="storekeeper@example.com")
    parser.add_argument("--password", default="store12345")
    args = parser.parse_args()

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    base = args.base_url.rstrip("/")

    with httpx.Client(base_url=base, timeout=30) as client:
        login = client.post(
            "/auth/login", json={"email": args.email, "password": args.password}
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print(f"Логін {args.email}: OK (токен отримано)")

        # Реальні id із заповненої бази для підстановки в path-параметри.
        ids = {
            "part_id": client.get("/parts", params={"limit": 1}, headers=headers)
            .json()[0]["id"],
            "workshop_id": client.get(
                "/workshops", params={"limit": 1}, headers=headers
            ).json()[0]["id"],
            "issue_id": client.get(
                "/issues", params={"limit": 1}, headers=headers
            ).json()[0]["id"],
            "user_id": 1,
        }

        failures = 0
        for path, methods in sorted(spec["paths"].items()):
            for method, operation in methods.items():
                if method != "get":
                    continue
                url = path
                for param, value in ids.items():
                    url = url.replace("{" + param + "}", str(value))
                resp = client.get(url, headers=headers)
                expected = 403 if operation["tags"][:1] == ["admin"] else 200
                status = "OK" if resp.status_code == expected else "НЕОЧІКУВАНО"
                if status != "OK":
                    failures += 1
                print(
                    f"{operation['operationId']:22} GET {url:32} "
                    f"-> {resp.status_code} (очік. {expected}) {status}"
                )

    print(f"\nПідсумок: {'усе за очікуванням' if not failures else f'невдач: {failures}'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
