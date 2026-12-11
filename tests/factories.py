"""Test data factories and small database inspection helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import (
    Beat,
    DayOfWeek,
    Distributor,
    Order,
    OrderItem,
    Outlet,
    Product,
    SalesRep,
    Visit,
)
from app.utils.helpers import local_day_bounds_utc

BUSINESS_TZ = ZoneInfo("Asia/Kolkata")

# Fixed geographic layout: 0 m, ~1,112 m and ~2,224 m north of the near outlet.
OUTLET_COORDS: dict[str, tuple[str, str]] = {
    "outlet_near": ("28.797500", "76.132200"),
    "outlet_mid": ("28.807500", "76.132200"),
    "outlet_far": ("28.817500", "76.132200"),
}
OUTLET_NAMES = {
    "outlet_near": "Near Kirana Store",
    "outlet_mid": "Midway General Store",
    "outlet_far": "Far Corner Supermart",
}

SKU_PRIMARY = "SKU-TEST-1KG"
SKU_SECONDARY = "SKU-TEST-500G"


@dataclass(frozen=True)
class Scenario:
    distributor_id: str
    rep_id: str
    other_rep_id: str
    beat_id: str | None
    outlets: dict[str, str]
    product_id: str
    secondary_product_id: str


def create_scenario(
    session: Session,
    *,
    day: DayOfWeek = DayOfWeek.MONDAY,
    with_beat: bool = True,
    credit_limit: str = "10000.00",
    current_due: str = "0.00",
    stock_qty: int = 100,
    secondary_stock_qty: int = 200,
    unit_price: str = "100.00",
    secondary_unit_price: str = "50.00",
) -> Scenario:
    distributor = Distributor(id="dist_test", name="Test Distributors", region_code="TS-001")
    rep = SalesRep(
        id="rep_test",
        name="Test Rep",
        phone="+91-90000-00001",
        distributor_id=distributor.id,
    )
    other_rep = SalesRep(
        id="rep_other",
        name="Other Rep",
        phone="+91-90000-00002",
        distributor_id=distributor.id,
    )
    session.add_all([distributor, rep, other_rep])
    session.flush()

    beat_id: str | None = None
    outlets: dict[str, str] = {}
    if with_beat:
        beat = Beat(
            id="beat_test",
            name="Test Monday Route",
            sales_rep_id=rep.id,
            day_of_week=day,
        )
        session.add(beat)
        session.flush()
        beat_id = beat.id

        for outlet_id, (lat, lng) in OUTLET_COORDS.items():
            session.add(
                Outlet(
                    id=outlet_id,
                    name=OUTLET_NAMES[outlet_id],
                    beat_id=beat.id,
                    lat=Decimal(lat),
                    lng=Decimal(lng),
                    credit_limit=Decimal(credit_limit),
                    current_due=Decimal(current_due),
                )
            )
            outlets[outlet_id] = outlet_id

    primary = Product(
        id="prod_test",
        distributor_id=distributor.id,
        sku_code=SKU_PRIMARY,
        name="Test Tea 1kg",
        unit_price=Decimal(unit_price),
        stock_qty=stock_qty,
    )
    secondary = Product(
        id="prod_test_2",
        distributor_id=distributor.id,
        sku_code=SKU_SECONDARY,
        name="Test Biscuits 500g",
        unit_price=Decimal(secondary_unit_price),
        stock_qty=secondary_stock_qty,
    )
    session.add_all([primary, secondary])
    session.commit()

    return Scenario(
        distributor_id=distributor.id,
        rep_id=rep.id,
        other_rep_id=other_rep.id,
        beat_id=beat_id,
        outlets=outlets,
        product_id=primary.id,
        secondary_product_id=secondary.id,
    )


def today_local() -> date:
    return datetime.now(BUSINESS_TZ).date()


def add_visit(
    session: Session,
    *,
    rep_id: str,
    outlet_id: str,
    when: datetime | None = None,
) -> Visit:
    visit = Visit(
        sales_rep_id=rep_id,
        outlet_id=outlet_id,
        lat=Decimal("28.797500"),
        lng=Decimal("76.132200"),
        distance_meters=Decimal("0.00"),
        checked_in_at=when or datetime.now(UTC),
    )
    session.add(visit)
    session.commit()
    return visit


def add_visit_on_local_day(
    session: Session,
    *,
    rep_id: str,
    outlet_id: str,
    day: date,
) -> Visit:
    start_utc, _ = local_day_bounds_utc(day, BUSINESS_TZ)
    return add_visit(
        session,
        rep_id=rep_id,
        outlet_id=outlet_id,
        when=start_utc + timedelta(hours=10),
    )


def outlet_due(outlet_id: str) -> Decimal:
    with SessionLocal() as session:
        outlet = session.get(Outlet, outlet_id)
        assert outlet is not None
        return outlet.current_due


def product_stock(sku_code: str) -> int:
    with SessionLocal() as session:
        stock = session.scalar(select(Product.stock_qty).where(Product.sku_code == sku_code))
        assert stock is not None
        return stock


def order_count() -> int:
    with SessionLocal() as session:
        return int(session.scalar(select(func.count(Order.id))) or 0)


def order_item_count() -> int:
    with SessionLocal() as session:
        return int(session.scalar(select(func.count(OrderItem.id))) or 0)


def visit_count() -> int:
    with SessionLocal() as session:
        return int(session.scalar(select(func.count(Visit.id))) or 0)
