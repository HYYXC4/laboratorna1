"""Експорт фіксованої OpenAPI-специфікації у spec.json (лабораторна 7).

Використання (з кореня проєкту):
    python scripts/export_openapi.py

Тест на дрейф (tests/test_openapi.py) порівнює вміст spec.json із
`app.openapi()` — після зміни маршрутів/схем треба перегенерувати файл
цією командою, інакше тест нагадає.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

SPEC_PATH = Path(__file__).resolve().parent.parent / "spec.json"


def main() -> None:
    spec = app.openapi()
    SPEC_PATH.write_text(
        json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"spec.json записано: {len(spec.get('paths', {}))} шляхів, "
          f"{sum(len(ops) for ops in spec.get('paths', {}).values())} операцій")


if __name__ == "__main__":
    main()
