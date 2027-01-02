"""Ланцюг міграцій: 0002 додає NOT NULL-колонку до таблиці з рядками.

Сценарій: upgrade до 0001 -> вставити рядок -> upgrade head (колонка
отримала backfill-значення і стала обов'язковою) -> downgrade до 0001
(колонки немає) -> upgrade head знову (рядок знову коректний).
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _alembic(db_path: Path, *args: str) -> None:
    import os

    env = dict(os.environ)
    # Sqlite URL: на Windows шляхи зі зворотними слешами треба замінити на прямі.
    env["DATABASE_URL"] = "sqlite:///" + str(db_path).replace("\\", "/")
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=PROJECT_ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def _condition_info(db_path: Path) -> tuple[bool, str | None]:
    """(колонка існує, чи порушується NOT NULL-конструкція) за PRAGMA table_info."""
    with sqlite3.connect(db_path) as conn:
        columns = {row[1]: row for row in conn.execute("PRAGMA table_info(parts)")}
    if "condition" not in columns:
        return False, None
    _cid, _name, _type, notnull, _dflt, _pk = columns["condition"]
    return True, ("notnull" if notnull else "nullable")


def test_migration_chain_with_existing_rows(tmp_path):
    db_path = tmp_path / "migrated.db"

    _alembic(db_path, "upgrade", "0001_initial")
    exists, _kind = _condition_info(db_path)
    assert exists is False

    # Рядок існує ДО другої міграції — саме цей випадок і є предметом завдання.
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO parts "
            "(sku, name, category, manufacturer, quantity_available, minimum_stock, attributes, created_at) "
            "VALUES ('OLD-0001', 'Стара деталь', 'engine', 'Bosch', 7, 1, '{}', CURRENT_TIMESTAMP)"
        )
        conn.commit()

    _alembic(db_path, "upgrade", "head")

    exists, kind = _condition_info(db_path)
    assert exists is True
    assert kind == "notnull"
    with sqlite3.connect(db_path) as conn:
        value = conn.execute(
            "SELECT condition FROM parts WHERE sku = 'OLD-0001'"
        ).fetchone()[0]
    assert value == "new"  # backfill із міграції 0002

    # Іменоване CHECK-обмеження на місці.
    with sqlite3.connect(db_path) as conn:
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='parts'"
        ).fetchone()[0]
    assert "ck_parts_condition_valid" in sql

    _alembic(db_path, "downgrade", "0001_initial")
    exists, _kind = _condition_info(db_path)
    assert exists is False

    _alembic(db_path, "upgrade", "head")
    exists, kind = _condition_info(db_path)
    assert exists is True and kind == "notnull"
