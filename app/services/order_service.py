"""Transactional secondary-order placement."""

from __future__ import annotations

from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApiError, ErrorCode
from app.models.enums import OrderStatus
from app.models.order import Order, OrderItem
from app.repositories.beat import BeatRepository
from app.repositories.order import OrderRepository
from app.repositories.outlet import OutletRepository
from app.repositories.product import ProductRepository
from app.repositories.sales_rep import SalesRepRepository
from app.repositories.visit import VisitRepository
from app.schemas.order import OrderCreateRequest
from app.utils.helpers import local_day_bounds_utc, money, utc_now


class OrderService:
    """Validates and atomically persists a secondary order.

    Locking strategy (consistent across every call):

    1. Lock the outlet row (``SELECT ... FOR UPDATE``) to serialise credit checks
       for the same store.
    2. Lock all requested product rows in ascending ``sku_code`` order in one
       query to serialise stock checks and avoid deadlocks.

    All validations run before any stock or outstanding-due mutation. A single
    transaction covers the order, its items, stock deduction and due update, so
    any failure rolls the whole operation back.
    """

    def __init__(self, session: Session, business_tz: ZoneInfo) -> None:
        self._session = session
        self._business_tz = business_tz
        self._reps = SalesRepRepository(session)
        self._beats = BeatRepository(session)
        self._outlets = OutletRepository(session)
        self._products = ProductRepository(session)
        self._visits = VisitRepository(session)
        self._orders = OrderRepository(session)

    def place_order(self, payload: OrderCreateRequest) -> Order:
        with self._session.begin():
            rep = self._reps.get(payload.sales_rep_id)
            if rep is None:
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.REP_NOT_FOUND,
                    message=(f"Sales representative '{payload.sales_rep_id}' was not found."),
                )

            # Lock first: every concurrent order for this outlet queues here.
            outlet = self._outlets.get_for_update(payload.outlet_id)
            if outlet is None:
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.OUTLET_NOT_FOUND,
                    message=f"Outlet '{payload.outlet_id}' was not found.",
                )

            beat = self._beats.get(outlet.beat_id)
            if beat is None:
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.BEAT_NOT_FOUND,
                    message=f"Beat for outlet '{outlet.id}' was not found.",
                )

            if beat.sales_rep_id != payload.sales_rep_id:
                raise ApiError(
                    status_code=403,
                    code=ErrorCode.REP_NOT_ASSIGNED_TO_OUTLET,
                    message=(
                        f"Sales representative '{payload.sales_rep_id}' is not "
                        f"assigned to outlet '{outlet.id}' through a beat."
                    ),
                )

            today = utc_now().astimezone(self._business_tz).date()
            day_start, day_end = local_day_bounds_utc(today, self._business_tz)
            if not self._visits.exists_for_window(
                rep_id=payload.sales_rep_id,
                outlet_id=payload.outlet_id,
                start_utc=day_start,
                end_utc=day_end,
            ):
                raise ApiError(
                    status_code=400,
                    code=ErrorCode.CHECK_IN_REQUIRED,
                    message=(
                        "A successful check-in at this outlet is required before "
                        "placing an order today."
                    ),
                )

            sku_codes = [item.sku_code for item in payload.items]
            products = self._products.lock_by_skus(rep.distributor_id, sku_codes)
            products_by_sku = {product.sku_code: product for product in products}

            missing = sorted(set(sku_codes) - products_by_sku.keys())
            if missing:
                raise ApiError(
                    status_code=400,
                    code=ErrorCode.SKU_NOT_FOUND,
                    message=(
                        "One or more SKUs do not exist in this distributor's "
                        f"catalogue: {', '.join(missing)}."
                    ),
                    details={"missing_sku_codes": missing},
                )

            insufficient = [
                {
                    "sku_code": item.sku_code,
                    "requested_qty": item.qty,
                    "available_qty": products_by_sku[item.sku_code].stock_qty,
                }
                for item in payload.items
                if item.qty > products_by_sku[item.sku_code].stock_qty
            ]
            if insufficient:
                summary = ", ".join(
                    f"{row['sku_code']} (requested {row['requested_qty']}, "
                    f"available {row['available_qty']})"
                    for row in insufficient
                )
                raise ApiError(
                    status_code=400,
                    code=ErrorCode.INSUFFICIENT_STOCK,
                    message=f"Insufficient stock: {summary}.",
                    details={"items": insufficient},
                )

            total_amount = money(
                sum(
                    (
                        products_by_sku[item.sku_code].unit_price * item.qty
                        for item in payload.items
                    ),
                    start=Decimal("0.00"),
                )
            )
            new_due = money(outlet.current_due + total_amount)

            if new_due > outlet.credit_limit:
                raise ApiError(
                    status_code=400,
                    code=ErrorCode.CREDIT_LIMIT_EXCEEDED,
                    message=(
                        f"Order total ({total_amount}) plus current due "
                        f"({money(outlet.current_due)}) exceeds outlet credit "
                        f"limit ({money(outlet.credit_limit)})."
                    ),
                    details={
                        "order_total": float(total_amount),
                        "current_due": float(outlet.current_due),
                        "credit_limit": float(outlet.credit_limit),
                    },
                )

            order = Order(
                outlet_id=outlet.id,
                sales_rep_id=rep.id,
                status=OrderStatus.CONFIRMED,
                total_amount=total_amount,
            )

            for item in payload.items:
                product = products_by_sku[item.sku_code]
                # Mutations happen only after every validation has passed.
                product.stock_qty -= item.qty
                order.items.append(
                    OrderItem(
                        product_id=product.id,
                        sku_code=product.sku_code,
                        qty=item.qty,
                        unit_price=product.unit_price,
                    )
                )

            outlet.current_due = new_due
            self._orders.add(order)
            self._session.flush()

        return order


def build_order_service(session: Session) -> OrderService:
    """Factory used by the API layer so timezone config stays in one place."""
    return OrderService(session, get_settings().business_tz)
