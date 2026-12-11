"""Secondary order and its line items."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy import Enum as SaEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import OrderStatus
from app.utils.helpers import new_id, utc_now

if TYPE_CHECKING:
    from app.models.outlet import Outlet
    from app.models.product import Product
    from app.models.sales_rep import SalesRep


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="ck_orders_total_non_negative"),
        Index("ix_orders_outlet_id", "outlet_id"),
        Index("ix_orders_sales_rep_id", "sales_rep_id"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("order"))
    outlet_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("outlets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sales_rep_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("sales_reps.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[OrderStatus] = mapped_column(
        SaEnum(
            OrderStatus,
            name="order_status",
            native_enum=False,
            length=9,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    outlet: Mapped[Outlet] = relationship(back_populates="orders")
    sales_rep: Mapped[SalesRep] = relationship(back_populates="orders")
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderItem.sku_code",
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        # Duplicate SKU lines are consolidated in the request schema; the
        # database constraint keeps that invariant even for direct writes.
        UniqueConstraint("order_id", "sku_code", name="uq_order_items_order_sku"),
        CheckConstraint("qty > 0", name="ck_order_items_qty_positive"),
        CheckConstraint("unit_price >= 0", name="ck_order_items_price_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("item"))
    order_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # Snapshot of the SKU code and price at order time.
    sku_code: Mapped[str] = mapped_column(String(50), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(back_populates="order_items")
