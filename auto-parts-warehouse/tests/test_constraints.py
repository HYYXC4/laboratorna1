"""Іменовані обмеження БД відхиляють невалідні дані (models + міграції)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Part, PartIssue, Workshop


def _part(**overrides) -> Part:
    data = {
        "sku": "TST-0001",
        "name": "Тестова деталь",
        "category": "engine",
        "manufacturer": "Bosch",
        "condition": "new",
        "quantity_available": 1,
        "attributes": {},
    }
    data.update(overrides)
    return Part(**data)


def test_unique_sku(db_session):
    db_session.add(_part())
    db_session.flush()
    db_session.add(_part(name="Дублікат sku"))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_negative_quantity_rejected_by_named_check(db_session):
    db_session.add(_part(quantity_available=-1))
    with pytest.raises(IntegrityError) as excinfo:
        db_session.flush()
    db_session.rollback()
    assert "ck_parts_quantity_available_non_negative" in str(excinfo.value) or "CHECK" in str(
        excinfo.value
    ).upper()


def test_invalid_condition_rejected(db_session):
    db_session.add(_part(condition="broken"))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_issue_quantity_and_dates_checks(db_session):
    part = _part()
    workshop = Workshop(code="WH-T1", name="Тестовий цех")
    db_session.add_all([part, workshop])
    db_session.flush()

    db_session.add(
        PartIssue(part_id=part.id, workshop_id=workshop.id, quantity=0)
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    issued_at = datetime.now(timezone.utc)
    db_session.add(
        PartIssue(
            part_id=part.id,
            workshop_id=workshop.id,
            quantity=1,
            issued_at=issued_at,
            returned_at=issued_at - timedelta(days=1),  # раніше за видачу
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
