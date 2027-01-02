"""N+1: кількість запитів репозиторію стала. Гонка: рівно одна успішна видача."""

from __future__ import annotations

import threading

import pytest
from sqlalchemy import event, func, select

from app.models import Part, PartIssue, Workshop
from app.repositories import IssueRepository
from app.services import InsufficientStockError, IssueService


class SelectCounter:
    def __init__(self) -> None:
        self.count = 0
        self.enabled = False

    def __call__(self, conn, cursor, statement, parameters, context, executemany) -> None:
        if self.enabled and statement.lstrip().upper().startswith("SELECT"):
            self.count += 1


@pytest.fixture()
def seeded(db_session):
    """20 видач із різними деталями та цехами — найгірший випадок для N+1."""
    parts = [
        Part(
            sku=f"N1-{i:03d}",
            name=f"Деталь {i}",
            category="engine",
            manufacturer="Bosch",
            condition="new",
            quantity_available=10,
            attributes={},
        )
        for i in range(20)
    ]
    workshops = [Workshop(code=f"WH-N{i:02d}", name=f"Цех {i}") for i in range(20)]
    db_session.add_all(parts + workshops)
    db_session.flush()
    db_session.add_all(
        [
            PartIssue(part_id=p.id, workshop_id=w.id, quantity=1)
            for p, w in zip(parts, workshops, strict=True)
        ]
    )
    db_session.commit()
    return db_session


def test_repository_list_query_count_is_constant(engine, SessionFactory, seeded):
    counter = SelectCounter()
    event.listen(engine, "before_cursor_execute", counter)

    n = 20
    # Наївно: 1 + 2N запитів (lazy load part і workshop на кожен рядок).
    with SessionFactory() as session:
        counter.count, counter.enabled = 0, True
        issues = list(session.scalars(select(PartIssue).limit(n)))
        _ = [f"{i.part.sku}->{i.workshop.code}" for i in issues]
        counter.enabled = False
        naive_queries = counter.count

    # Репозиторій: стало 3 запити (видачі + деталі + цехи через selectinload).
    with SessionFactory() as session:
        counter.count, counter.enabled = 0, True
        issues = IssueRepository(session).list(limit=n)
        _ = [f"{i.part.sku}->{i.workshop.code}" for i in issues]
        result = [f"{i.part.sku}->{i.workshop.code}" for i in issues]
        counter.enabled = False
        fixed_queries = counter.count

    assert naive_queries == 1 + 2 * n
    assert fixed_queries <= 3
    assert result  # дані повернулися обома шляхами


def test_concurrent_issue_of_last_unit_exactly_one_wins(db_session, SessionFactory):
    part = Part(
        sku="RACE-0001",
        name="Остання деталь",
        category="engine",
        manufacturer="Bosch",
        condition="new",
        quantity_available=1,
        attributes={},
    )
    workshop = Workshop(code="WH-R1", name="Цех гонки")
    db_session.add_all([part, workshop])
    db_session.flush()
    part_id, workshop_id = part.id, workshop.id
    db_session.commit()

    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def worker() -> None:
        barrier.wait(timeout=10)
        session = SessionFactory()
        try:
            IssueService(session).issue_part(
                part_id=part_id, workshop_id=workshop_id, quantity=1
            )
            session.commit()
            outcomes.append("ok")
        except InsufficientStockError:
            session.rollback()
            outcomes.append("insufficient")
        finally:
            session.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(outcomes) == ["insufficient", "ok"]

    with SessionFactory() as session:
        stock = session.scalar(select(Part.quantity_available).where(Part.id == part_id))
        issues = session.scalar(
            select(func.count()).select_from(PartIssue).where(PartIssue.part_id == part_id)
        )
    assert stock == 0
    assert issues == 1
