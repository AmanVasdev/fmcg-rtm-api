"""Concurrency test: two orders must not oversell the same stock."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from app.core.exceptions import ApiError
from app.db.session import SessionLocal
from app.schemas.order import OrderCreateRequest
from app.services.order_service import OrderService
from tests.factories import (
    BUSINESS_TZ,
    SKU_PRIMARY,
    create_scenario,
    order_count,
    outlet_due,
    product_stock,
)


def test_concurrent_orders_cannot_oversell_stock(client, db) -> None:
    create_scenario(db, stock_qty=10)
    check_in = client.post(
        "/api/v1/visits/check-in",
        json={
            "sales_rep_id": "rep_test",
            "outlet_id": "outlet_near",
            "lat": 28.7975,
            "lng": 76.1322,
        },
    )
    assert check_in.status_code == 201

    payload = OrderCreateRequest.model_validate(
        {
            "sales_rep_id": "rep_test",
            "outlet_id": "outlet_near",
            "items": [{"sku_code": SKU_PRIMARY, "qty": 6}],
        }
    )
    barrier = threading.Barrier(2)

    def place() -> str:
        barrier.wait(timeout=5)
        with SessionLocal() as session:
            try:
                OrderService(session, BUSINESS_TZ).place_order(payload)
                return "CONFIRMED"
            except ApiError as exc:
                return str(exc.code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(lambda _: place(), range(2)))

    assert results == ["CONFIRMED", "INSUFFICIENT_STOCK"]
    assert product_stock(SKU_PRIMARY) == 4
    assert outlet_due("outlet_near") == 600
    assert order_count() == 1
