"""Transactional secondary order integration tests."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from tests.factories import (
    SKU_PRIMARY,
    SKU_SECONDARY,
    add_visit_on_local_day,
    create_scenario,
    order_count,
    order_item_count,
    outlet_due,
    product_stock,
    today_local,
)


def _check_in(client, *, rep_id: str = "rep_test", outlet_id: str = "outlet_near"):
    response = client.post(
        "/api/v1/visits/check-in",
        json={
            "sales_rep_id": rep_id,
            "outlet_id": outlet_id,
            "lat": 28.7975,
            "lng": 76.1322,
        },
    )
    assert response.status_code == 201
    return response


def _place_order(
    client,
    items: list[dict],
    *,
    rep_id: str = "rep_test",
    outlet_id: str = "outlet_near",
):
    return client.post(
        "/api/v1/orders",
        json={
            "sales_rep_id": rep_id,
            "outlet_id": outlet_id,
            "items": items,
        },
    )


def test_successful_order_updates_stock_and_due(client, db) -> None:
    create_scenario(db, stock_qty=100, secondary_stock_qty=200)
    _check_in(client)

    response = _place_order(
        client,
        [
            {"sku_code": SKU_PRIMARY, "qty": 3},
            {"sku_code": SKU_SECONDARY, "qty": 2},
        ],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "CONFIRMED"
    assert body["total_amount"] == 400.0
    assert len(body["items"]) == 2
    assert order_count() == 1
    assert order_item_count() == 2
    assert product_stock(SKU_PRIMARY) == 97
    assert product_stock(SKU_SECONDARY) == 198
    assert outlet_due("outlet_near") == Decimal("400.00")


def test_duplicate_sku_lines_are_consolidated(client, db) -> None:
    create_scenario(db, stock_qty=10)
    _check_in(client)

    response = _place_order(
        client,
        [
            {"sku_code": SKU_PRIMARY, "qty": 1},
            {"sku_code": SKU_PRIMARY, "qty": 2},
        ],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["total_amount"] == 300.0
    assert len(body["items"]) == 1
    assert body["items"][0]["qty"] == 3
    assert product_stock(SKU_PRIMARY) == 7


def test_insufficient_stock_rejects_whole_order(client, db) -> None:
    create_scenario(db, stock_qty=10, secondary_stock_qty=5)
    _check_in(client)

    response = _place_order(
        client,
        [
            {"sku_code": SKU_PRIMARY, "qty": 2},
            {"sku_code": SKU_SECONDARY, "qty": 6},
        ],
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "INSUFFICIENT_STOCK"
    assert body["details"]["items"] == [
        {
            "sku_code": SKU_SECONDARY,
            "requested_qty": 6,
            "available_qty": 5,
        }
    ]
    # No partial changes: the valid line was not deducted either.
    assert product_stock(SKU_PRIMARY) == 10
    assert product_stock(SKU_SECONDARY) == 5
    assert outlet_due("outlet_near") == Decimal("0.00")
    assert order_count() == 0
    assert order_item_count() == 0


def test_credit_limit_exceeded_rejects_whole_order(client, db) -> None:
    create_scenario(db, credit_limit="10000.00", current_due="9500.00")
    _check_in(client)

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 6}],
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "CREDIT_LIMIT_EXCEEDED"
    assert "600.00" in body["message"]
    assert product_stock(SKU_PRIMARY) == 100
    assert outlet_due("outlet_near") == Decimal("9500.00")
    assert order_count() == 0
    assert order_item_count() == 0


def test_order_exactly_at_credit_limit_is_accepted(client, db) -> None:
    create_scenario(db, credit_limit="10000.00", current_due="9500.00")
    _check_in(client)

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 5}],
    )

    assert response.status_code == 201
    assert outlet_due("outlet_near") == Decimal("10000.00")


def test_order_requires_same_day_check_in(client, db) -> None:
    create_scenario(db)

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 1}],
    )

    assert response.status_code == 400
    assert response.json()["error"] == "CHECK_IN_REQUIRED"
    assert product_stock(SKU_PRIMARY) == 100
    assert outlet_due("outlet_near") == Decimal("0.00")
    assert order_count() == 0


def test_previous_day_check_in_does_not_satisfy_prerequisite(client, db) -> None:
    create_scenario(db)
    yesterday = today_local() - timedelta(days=1)
    add_visit_on_local_day(
        db,
        rep_id="rep_test",
        outlet_id="outlet_near",
        day=yesterday,
    )

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 1}],
    )

    assert response.status_code == 400
    assert response.json()["error"] == "CHECK_IN_REQUIRED"


def test_unknown_sku_rejects_order_without_changes(client, db) -> None:
    create_scenario(db)
    _check_in(client)

    response = _place_order(
        client,
        [{"sku_code": "SKU-DOES-NOT-EXIST", "qty": 1}],
    )

    assert response.status_code == 400
    assert response.json()["error"] == "SKU_NOT_FOUND"
    assert product_stock(SKU_PRIMARY) == 100
    assert outlet_due("outlet_near") == Decimal("0.00")
    assert order_count() == 0


def test_rep_must_be_assigned_to_outlet_for_order(client, db) -> None:
    create_scenario(db)
    _check_in(client)

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 1}],
        rep_id="rep_other",
    )

    assert response.status_code == 403
    assert response.json()["error"] == "REP_NOT_ASSIGNED_TO_OUTLET"
    assert order_count() == 0


def test_unknown_rep_and_outlet_return_404(client, db) -> None:
    create_scenario(db)

    missing_rep = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 1}],
        rep_id="ghost",
    )
    assert missing_rep.status_code == 404
    assert missing_rep.json()["error"] == "REP_NOT_FOUND"

    missing_outlet = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 1}],
        outlet_id="ghost",
    )
    assert missing_outlet.status_code == 404
    assert missing_outlet.json()["error"] == "OUTLET_NOT_FOUND"


def test_invalid_order_payload_is_rejected(client, db) -> None:
    create_scenario(db)

    response = _place_order(
        client,
        [{"sku_code": SKU_PRIMARY, "qty": 0}],
    )

    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "VALIDATION_ERROR"
    assert order_count() == 0
