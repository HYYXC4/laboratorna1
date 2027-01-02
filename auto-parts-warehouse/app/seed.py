"""Наповнення бази детермінованими даними.

За замовчуванням створюється рівно 2000 рядків:

* 400 деталей (``parts``),
* 100 цехів (``workshops``),
* 1500 видач (``part_issues``), з них ~40 % повернуто.

Сумарна кількість одиниць у видачах узгоджена з початковим залишком:
неповернута видача зменшує ``quantity_available``, повернута — ні, тож
лічильник ніколи не йде в мінус.

Запуск: ``python -m app.seed`` (повторний запуск без ``--reset`` нічого
не робить, щоб випадково не подвоїти дані).
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.db import session_scope
from app.models import PART_CONDITIONS, Account, Part, PartIssue, RevokedToken, Workshop
from app.security import hash_password

_CATEGORIES = [
    ("brakes", "Гальмівна колодка"),
    ("engine", "Фільтр масляний"),
    ("engine", "Свічка запалювання"),
    ("suspension", "Амортизатор передній"),
    ("suspension", "Опора амортизатора"),
    ("electrical", "Акумуляторна батарея"),
    ("electrical", "Генератор"),
    ("transmission", "Диск зчеплення"),
    ("cooling", "Радіатор охолодження"),
    ("cooling", "Помпа водяна"),
    ("steering", "Наконечник рульової тяги"),
    ("body", "Бампер передній"),
]
_MANUFACTURERS = ["Bosch", "Denso", "SKF", "Valeo", "Febi", "NGK", "Continental", "Mahle"]
_RESPONSIBLE = [
    "Олександр Шевченко",
    "Марія Коваленко",
    "Іван Бондар",
    "Олена Мельник",
    "Дмитро Кравчук",
    "Наталія Поліщук",
    "Сергій Ткаченко",
    "Юлія Василенко",
]
_WORKSHOP_TYPES = [
    "Цех механічної обробки",
    "Цех складання двигунів",
    "Цех кузовних робіт",
    "Цех електрообладнання",
    "Ремонтний цех",
    "Цех ходової частини",
]


def seed(*, parts_count: int, workshops_count: int, issues_count: int, reset: bool) -> None:
    rng = random.Random(42)
    now = datetime.now(timezone.utc)

    with session_scope() as session:
        existing = session.scalar(select(func.count()).select_from(Part)) or 0
        if existing and not reset:
            print(f"База вже наповнена ({existing} деталей). Для перезапису: --reset")
            return
        if reset:
            session.query(RevokedToken).delete()
            session.query(PartIssue).delete()
            session.query(Part).delete()
            session.query(Workshop).delete()
            session.query(Account).delete()
            session.flush()

        # Демо-акаунти лабораторної 5 (лише для локальної бази; не для продакшну).
        account_specs = [
            ("admin@example.com", "admin12345", "admin", "Адміністратор складу"),
            ("storekeeper@example.com", "store12345", "employee", "Комірник Іван"),
            ("customer@example.com", "user12345", "user", "Замовник Олена"),
        ] + [
            (f"customer{i}@example.com", "user12345", "user", f"Замовник №{i}")
            for i in range(2, 11)
        ]
        accounts = [
            Account(
                email=email,
                password_hash=hash_password(password),
                role=role,
                full_name=full_name,
            )
            for email, password, role, full_name in account_specs
        ]
        session.add_all(accounts)
        session.flush()
        customers = [a for a in accounts if a.role == "user"]

        workshops = [
            Workshop(
                code=f"WH-{i:03d}",
                name=f"{_WORKSHOP_TYPES[i % len(_WORKSHOP_TYPES)]} №{i // len(_WORKSHOP_TYPES) + 1}",
                responsible_person=_RESPONSIBLE[i % len(_RESPONSIBLE)],
                is_active=(i % 10 != 9),
            )
            for i in range(1, workshops_count + 1)
        ]

        parts: list[Part] = []
        remaining: dict[int, int] = {}
        for i in range(1, parts_count + 1):
            category, base_name = _CATEGORIES[(i - 1) % len(_CATEGORIES)]
            manufacturer = _MANUFACTURERS[(i - 1) % len(_MANUFACTURERS)]
            stock = rng.randint(40, 120)
            part = Part(
                sku=f"{category.upper()[:3]}-{i:04d}",
                name=f"{base_name} {manufacturer} тип {i}",
                category=category,
                manufacturer=manufacturer,
                condition=rng.choices(PART_CONDITIONS, weights=[70, 20, 10])[0],
                quantity_available=stock,  # скоригуємо після генерації видач
                unit="шт",
                minimum_stock=rng.randint(0, 10),
                unit_price=Decimal(rng.randint(150, 25000)) + Decimal("0.99"),
                attributes={
                    "weight_kg": round(rng.uniform(0.1, 18.0), 2),
                    "oem_cross_reference": [f"OE-{i:05d}", f"OE-{i + 10000:05d}"],
                    "warranty_months": rng.choice([6, 12, 24, 36]),
                    "supplier": manufacturer,
                },
            )
            parts.append(part)
        session.add_all(workshops + parts)
        session.flush()

        issues: list[PartIssue] = []
        for _ in range(issues_count):
            part = rng.choice(parts)
            workshop = rng.choice(workshops)
            quantity = rng.randint(1, 3)
            issued_at = now - timedelta(days=rng.randint(31, 365), hours=rng.randint(0, 23))
            is_returned = rng.random() < 0.4
            if not is_returned and remaining.get(part.id, part.quantity_available) < quantity:
                is_returned = True  # не списуємо більше, ніж є на складі
            if not is_returned:
                remaining[part.id] = remaining.get(part.id, part.quantity_available) - quantity
            issues.append(
                PartIssue(
                    part_id=part.id,
                    workshop_id=workshop.id,
                    owner_id=rng.choice(customers).id,
                    quantity=quantity,
                    issued_at=issued_at,
                    returned_at=issued_at + timedelta(days=rng.randint(1, 30)) if is_returned else None,
                )
            )
        # Фінальний лічильник кожної деталі = початковий запас мінус неповернуті видачі.
        for part in parts:
            if part.id in remaining:
                part.quantity_available = remaining[part.id]
        session.add_all(issues)
        session.flush()

    total = parts_count + workshops_count + issues_count
    print(
        f"Готово: {parts_count} деталей + {workshops_count} цехів + "
        f"{issues_count} видач = {total} рядків (плюс демо-акаунти лабораторної 5: "
        "admin@example.com / admin12345, storekeeper@example.com / store12345, "
        "customer@example.com / user12345)."
    )


def main() -> None:
    try:  # Windows-консоль у cp1251: український текст виводимо в UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Seed бази даних складу автозапчастин")
    parser.add_argument("--parts", type=int, default=400)
    parser.add_argument("--workshops", type=int, default=100)
    parser.add_argument("--issues", type=int, default=1500)
    parser.add_argument("--reset", action="store_true", help="спочатку видалити наявні дані")
    args = parser.parse_args()
    seed(
        parts_count=args.parts,
        workshops_count=args.workshops,
        issues_count=args.issues,
        reset=args.reset,
    )


if __name__ == "__main__":
    main()
