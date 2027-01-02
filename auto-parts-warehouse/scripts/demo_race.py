"""Відтворення гонки на лічильнику запасу та її виправлення.

Сценарій в обох фазах однаковий: на складі рівно 1 одиниця деталі, два
паралельні потоки одночасно намагаються видати по 1 одиниці двом цехам.

* Фаза 1 (наївно, антипатерн у цій функції): обидва потоки читають
  ``quantity_available == 1`` ДО паузи, після паузи обидва списують —
  маємо 2 видачі з 1 наявної одиниці (oversell, запас «0» приховав факт).
* Фаза 2 (``IssueService.issue_part``): атомарний UPDATE з умовою
  ``quantity_available >= qty`` — рівно один потік успішний, другий
  отримує InsufficientStockError.

Запуск (потрібні застосовані міграції)::

    python scripts/demo_race.py
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db import SessionLocal, session_scope
from app.models import Part, PartIssue, Workshop
from app.services import InsufficientStockError, IssueService

DEMO_SKU = "DEMO-RACE-001"
DEMO_CODE = "DEMO-WH"


def reset_demo_data() -> tuple[int, int]:
    """Створює чисту пару (деталь із запасом 1, цех) і повертає їх id."""
    with session_scope() as session:
        old_part = session.scalar(select(Part).where(Part.sku == DEMO_SKU))
        if old_part is not None:
            session.query(PartIssue).filter_by(part_id=old_part.id).delete()
            session.delete(old_part)
        old_workshop = session.scalar(select(Workshop).where(Workshop.code == DEMO_CODE))
        if old_workshop is not None:
            session.delete(old_workshop)
        session.flush()
        part = Part(
            sku=DEMO_SKU,
            name="Деталь для демо гонки",
            category="demo",
            manufacturer="Demo",
            condition="new",
            quantity_available=1,
            minimum_stock=0,
            attributes={},
        )
        workshop = Workshop(code=DEMO_CODE, name="Демо-цех", responsible_person="Демо")
        session.add_all([part, workshop])
        session.flush()
        return part.id, workshop.id


def cleanup_demo_data() -> None:
    with session_scope() as session:
        part = session.scalar(select(Part).where(Part.sku == DEMO_SKU))
        if part is not None:
            session.query(PartIssue).filter_by(part_id=part.id).delete()
            session.delete(part)
        workshop = session.scalar(select(Workshop).where(Workshop.code == DEMO_CODE))
        if workshop is not None:
            session.delete(workshop)


def run_two_workers(task) -> list[str]:
    """Запускає task(worker_no) у двох потоках з одного бар'єра."""
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def worker(no: int) -> None:
        barrier.wait(timeout=10)
        outcomes.append(task(no))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return outcomes


def naive_issue(part_id: int, workshop_id: int) -> str:
    """АНТИПАТЕРН: read-modify-write лічильника у Python (не використовувати!)."""
    session = SessionLocal()
    try:
        part = session.get(Part, part_id)
        assert part is not None
        available = part.quantity_available  # прочитали
        time.sleep(0.3)  # у реальному коді тут — будь-яка інша робота/затримка мережі
        if available < 1:
            return "відмовлено: запасу немає"
        part.quantity_available = available - 1  # записали значення, обчислене ДО паузи
        session.add(
            PartIssue(part_id=part_id, workshop_id=workshop_id, quantity=1)
        )
        session.commit()
        return "видачу створено"
    except Exception as exc:  # у наївній фазі показуємо все, що сталося
        session.rollback()
        return f"помилка: {type(exc).__name__}: {exc}"
    finally:
        session.close()


def fixed_issue(part_id: int, workshop_id: int) -> str:
    """Виправлений шлях: IssueService (атомарний UPDATE ... WHERE quantity_available >= qty)."""
    session = SessionLocal()
    try:
        IssueService(session).issue_part(part_id=part_id, workshop_id=workshop_id, quantity=1)
        session.commit()
        return "видачу створено"
    except InsufficientStockError:
        session.rollback()
        return "відмовлено: InsufficientStockError"
    except Exception as exc:
        session.rollback()
        return f"помилка: {type(exc).__name__}: {exc}"
    finally:
        session.close()


def snapshot(part_id: int) -> tuple[int, int]:
    with session_scope() as session:
        stock = session.scalar(select(Part.quantity_available).where(Part.id == part_id))
        issues = session.query(PartIssue).filter_by(part_id=part_id).count()
        return stock or 0, issues


def phase(title: str, task, part_id: int, workshop_id: int) -> tuple[int, int]:
    outcomes = run_two_workers(lambda no: task(part_id, workshop_id))
    stock, issues = snapshot(part_id)
    print(f"\n[{title}]")
    for outcome in outcomes:
        print(f"  потік: {outcome}")
    print(f"  підсумок: видач створено={issues}, залишок на складі={stock}")
    return stock, issues


def main() -> None:
    try:  # Windows-консоль у cp1251: український текст виводимо в UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    part_id, workshop_id = reset_demo_data()
    try:
        # Фаза 1: наївно — обидва потоки «бачать» запас 1 і обидва списують.
        _, naive_issues = phase("НАЇВНА реалізація (read-modify-write)", naive_issue, part_id, workshop_id)
        # Скидаємо стан для другої фази.
        with session_scope() as session:
            session.query(PartIssue).filter_by(part_id=part_id).delete()
            part = session.get(Part, part_id)
            assert part is not None
            part.quantity_available = 1

        # Фаза 2: атомарне списання — проходить рівно одна видача.
        _, fixed_issues = phase("ВИПРАВЛЕНА реалізація (IssueService)", fixed_issue, part_id, workshop_id)

        print(
            f"\nВисновок: наївно створено видач={naive_issues} при запасі 1 (oversell!), "
            f"виправлено — видач={fixed_issues} (коректно)."
        )
        assert naive_issues == 2, "Очікувався oversell у наївній фазі"
        assert fixed_issues == 1, "Виправлена фаза має створити рівно одну видачу"
    finally:
        cleanup_demo_data()


if __name__ == "__main__":
    main()
