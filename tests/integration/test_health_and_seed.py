"""Health and seed tests."""

from __future__ import annotations

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import (
    Beat,
    Distributor,
    Outlet,
    Product,
    SalesRep,
)
from seed import _seed


def test_health_endpoint_checks_database(client) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "version": "1.0.0",
    }


def test_seed_is_idempotent(db) -> None:
    for _ in range(2):
        with SessionLocal() as session, session.begin():
            _seed(session)

    with SessionLocal() as session:
        assert session.scalar(select(func.count(Distributor.id))) == 1
        assert session.scalar(select(func.count(SalesRep.id))) == 2
        assert session.scalar(select(func.count(Beat.id))) == 2
        assert session.scalar(select(func.count(Outlet.id))) == 5
        assert session.scalar(select(func.count(Product.id))) == 5

        days = set(session.scalars(select(Beat.day_of_week)).all())
        assert {day.value for day in days} == {"MONDAY", "TUESDAY"}
