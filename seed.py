"""Idempotent development seed data.

Run with::

    python seed.py

The script applies Alembic migrations first, then inserts a realistic Indian
FMCG distributor, two reps, two weekday beats, five outlets and five SKUs.
Existing rows are left untouched so re-running never duplicates data and never
resets live stock or outstanding dues.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from alembic import command
from app.db.session import SessionLocal
from app.models import (
    Beat,
    DayOfWeek,
    Distributor,
    Outlet,
    Product,
    SalesRep,
    Visit,
)

ROOT = Path(__file__).resolve().parent


def _upgrade_database() -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(config, "head")


def _get_or_create[T](
    session: Session,
    model: type[T],
    primary_key: str,
    **values: Any,
) -> T:
    instance = session.get(model, primary_key)
    if instance is None:
        instance = model(id=primary_key, **values)
        session.add(instance)
        session.flush()
    return instance


def _seed(session: Session) -> None:
    distributor = _get_or_create(
        session,
        Distributor,
        "dist_1",
        name="XYZ Central Distributors",
        region_code="HR-ROH",
    )

    rep_1 = _get_or_create(
        session,
        SalesRep,
        "rep_1",
        name="Ravi Kumar",
        phone="+91-98100-10001",
        distributor_id=distributor.id,
    )
    rep_2 = _get_or_create(
        session,
        SalesRep,
        "rep_2",
        name="Neha Sharma",
        phone="+91-98100-10002",
        distributor_id=distributor.id,
    )

    beat_101 = _get_or_create(
        session,
        Beat,
        "beat_101",
        name="North Market Route",
        sales_rep_id=rep_1.id,
        day_of_week=DayOfWeek.MONDAY,
    )
    beat_102 = _get_or_create(
        session,
        Beat,
        "beat_102",
        name="South Bazaar Route",
        sales_rep_id=rep_2.id,
        day_of_week=DayOfWeek.TUESDAY,
    )

    outlets = [
        (
            "out_1",
            "City Corner General Store",
            beat_101.id,
            "28.797500",
            "76.132200",
            "10000.00",
            "2500.00",
        ),
        (
            "out_2",
            "Krishna Kirana Store",
            beat_101.id,
            "28.802100",
            "76.137800",
            "12000.00",
            "1500.00",
        ),
        ("out_3", "Sharma Supermart", beat_101.id, "28.791200", "76.126500", "15000.00", "3200.00"),
        (
            "out_4",
            "Gupta Provision Store",
            beat_102.id,
            "28.890100",
            "76.610200",
            "20000.00",
            "5000.00",
        ),
        ("out_5", "Annapurna Grocery", beat_102.id, "28.884500", "76.618700", "18000.00", "0.00"),
    ]
    for outlet_id, name, beat_id, lat, lng, limit, due in outlets:
        _get_or_create(
            session,
            Outlet,
            outlet_id,
            name=name,
            beat_id=beat_id,
            lat=Decimal(lat),
            lng=Decimal(lng),
            credit_limit=Decimal(limit),
            current_due=Decimal(due),
        )

    products = [
        ("prod_1", "SKU-TEA-500G", "Tata Tea Premium 500g", "285.00", 500),
        ("prod_2", "SKU-BISC-100G", "Parle-G Biscuit 100g", "10.00", 2000),
        ("prod_3", "SKU-SNACK-200G", "Haldiram's Aloo Bhujia 200g", "55.00", 300),
        ("prod_4", "SKU-HOME-1KG", "Surf Excel Easy Wash 1kg", "140.00", 150),
        ("prod_5", "SKU-ATTA-5KG", "Aashirvaad Atta 5kg", "260.00", 400),
    ]
    for product_id, sku, name, price, stock in products:
        _get_or_create(
            session,
            Product,
            product_id,
            distributor_id=distributor.id,
            sku_code=sku,
            name=name,
            unit_price=Decimal(price),
            stock_qty=stock,
        )


def main() -> None:
    _upgrade_database()
    with SessionLocal() as session:
        with session.begin():
            _seed(session)

        counts = {
            "distributors": session.scalar(select(func.count(Distributor.id))),
            "sales_reps": session.scalar(select(func.count(SalesRep.id))),
            "beats": session.scalar(select(func.count(Beat.id))),
            "outlets": session.scalar(select(func.count(Outlet.id))),
            "products": session.scalar(select(func.count(Product.id))),
            "visits": session.scalar(select(func.count(Visit.id))),
        }

    print("Seed complete. Current row counts:")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    print("\nDemo IDs: rep_1 / rep_2, out_1..out_5, SKU-TEA-500G etc.")


if __name__ == "__main__":
    main()
