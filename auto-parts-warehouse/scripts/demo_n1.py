"""Відтворення проблеми N+1 і її виправлення на списку видач.

Обидва підходи повертають однакові дані — список видач із вкладеними
деталлю та цехом, — але різною кількістю SQL-запитів:

* наївно: 1 запит на список + по 1 на деталь і цех кожного рядка (1 + 2N);
* через репозиторій із ``selectinload``: сталі 3 запити незалежно від N.

Запуск (потрібні застосовані міграції та seed)::

    python scripts/demo_n1.py [--limit 50]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import event, select

from app.db import SessionLocal, engine
from app.models import PartIssue
from app.repositories import IssueRepository


class SelectCounter:
    """Рахує лише SELECT-и, виконані SQLAlchemy за вікном вимірювання."""

    def __init__(self) -> None:
        self.count = 0
        self.enabled = False

    def __call__(self, conn, cursor, statement, parameters, context, executemany) -> None:
        if self.enabled and statement.lstrip().upper().startswith("SELECT"):
            self.count += 1


counter = SelectCounter()
event.listen(engine, "before_cursor_execute", counter)


def naive_list(limit: int) -> list[str]:
    """Антипатерн: ліниве завантаження part/workshop усередині циклу."""
    with SessionLocal() as session:
        issues = list(session.scalars(select(PartIssue).limit(limit)))
        # Кожен доступ issue.part / issue.workshop — окремий SELECT (N+1).
        return [f"{i.part.sku} -> {i.workshop.code}" for i in issues]


def fixed_list(limit: int) -> list[str]:
    """Через репозиторій: selectinload підвантажує вкладене сталою кількістю запитів."""
    with SessionLocal() as session:
        issues = IssueRepository(session).list(limit=limit)
        return [f"{i.part.sku} -> {i.workshop.code}" for i in issues]


def measure(fn, limit: int) -> tuple[list[str], int]:
    counter.count = 0
    counter.enabled = True
    try:
        rows = fn(limit)
    finally:
        counter.enabled = False
    return rows, counter.count


def main() -> None:
    try:  # Windows-консоль у cp1251: український текст виводимо в UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Демо N+1")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()

    naive_rows, naive_queries = measure(naive_list, args.limit)
    fixed_rows, fixed_queries = measure(fixed_list, args.limit)

    if not naive_rows:
        raise SystemExit("У базі немає видач. Виконайте: python -m app.seed")
    assert naive_rows == fixed_rows, "Результати наївного та виправленого запитів розійшлися"

    n = len(naive_rows)
    print(f"Рядків у списку: {n}")
    print(f"{'Підхід':<44}{'SELECT-запитів':>16}")
    print(f"{'Наївно (lazy load у циклі)':<44}{naive_queries:>16}   (очікується 1 + 2×N)")
    print(f"{'Репозиторій (selectinload)':<44}{fixed_queries:>16}   (сталі 3, незалежно від N)")
    print(f"\nПерші рядки: {naive_rows[:3]}")


if __name__ == "__main__":
    main()
