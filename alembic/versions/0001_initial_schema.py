"""Initial schema: distributors, reps, beats, outlets, products, visits, orders.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DAY_OF_WEEK = sa.Enum(
    "MONDAY",
    "TUESDAY",
    "WEDNESDAY",
    "THURSDAY",
    "FRIDAY",
    "SATURDAY",
    "SUNDAY",
    name="day_of_week",
    native_enum=False,
    length=9,
    create_constraint=True,
)
ORDER_STATUS = sa.Enum(
    "CONFIRMED",
    "REJECTED",
    name="order_status",
    native_enum=False,
    length=9,
    create_constraint=True,
)


def upgrade() -> None:
    op.create_table(
        "distributors",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("region_code", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_distributors_region_code", "distributors", ["region_code"])

    op.create_table(
        "sales_reps",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("distributor_id", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["distributor_id"], ["distributors.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_reps_distributor_id", "sales_reps", ["distributor_id"])

    op.create_table(
        "beats",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("sales_rep_id", sa.String(length=32), nullable=False),
        sa.Column("day_of_week", DAY_OF_WEEK, nullable=False),
        sa.ForeignKeyConstraint(["sales_rep_id"], ["sales_reps.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sales_rep_id", "day_of_week", name="uq_beats_rep_day"),
    )

    op.create_table(
        "outlets",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("beat_id", sa.String(length=32), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("credit_limit", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("current_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint("lat BETWEEN -90 AND 90", name="ck_outlets_lat_range"),
        sa.CheckConstraint("lng BETWEEN -180 AND 180", name="ck_outlets_lng_range"),
        sa.CheckConstraint("credit_limit >= 0", name="ck_outlets_credit_limit_non_negative"),
        sa.CheckConstraint("current_due >= 0", name="ck_outlets_current_due_non_negative"),
        sa.ForeignKeyConstraint(["beat_id"], ["beats.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outlets_beat_id", "outlets", ["beat_id"])

    op.create_table(
        "products",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("distributor_id", sa.String(length=32), nullable=False),
        sa.Column("sku_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("stock_qty", sa.Integer(), nullable=False),
        sa.CheckConstraint("unit_price >= 0", name="ck_products_unit_price_non_negative"),
        sa.CheckConstraint("stock_qty >= 0", name="ck_products_stock_non_negative"),
        sa.ForeignKeyConstraint(["distributor_id"], ["distributors.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("distributor_id", "sku_code", name="uq_products_distributor_sku"),
    )

    op.create_table(
        "visits",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("sales_rep_id", sa.String(length=32), nullable=False),
        sa.Column("outlet_id", sa.String(length=32), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("distance_meters", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["outlet_id"], ["outlets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["sales_rep_id"], ["sales_reps.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_visits_rep_outlet_time",
        "visits",
        ["sales_rep_id", "outlet_id", "checked_in_at"],
    )
    op.create_index("ix_visits_rep_time", "visits", ["sales_rep_id", "checked_in_at"])

    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("outlet_id", sa.String(length=32), nullable=False),
        sa.Column("sales_rep_id", sa.String(length=32), nullable=False),
        sa.Column("status", ORDER_STATUS, nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_amount >= 0", name="ck_orders_total_non_negative"),
        sa.ForeignKeyConstraint(["outlet_id"], ["outlets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["sales_rep_id"], ["sales_reps.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_orders_outlet_id", "orders", ["outlet_id"])
    op.create_index("ix_orders_sales_rep_id", "orders", ["sales_rep_id"])

    op.create_table(
        "order_items",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("order_id", sa.String(length=40), nullable=False),
        sa.Column("product_id", sa.String(length=32), nullable=False),
        sa.Column("sku_code", sa.String(length=50), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint("qty > 0", name="ck_order_items_qty_positive"),
        sa.CheckConstraint("unit_price >= 0", name="ck_order_items_price_non_negative"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", "sku_code", name="uq_order_items_order_sku"),
    )


def downgrade() -> None:
    op.drop_table("order_items")
    op.drop_index("ix_orders_sales_rep_id", table_name="orders")
    op.drop_index("ix_orders_outlet_id", table_name="orders")
    op.drop_table("orders")
    op.drop_index("ix_visits_rep_time", table_name="visits")
    op.drop_index("ix_visits_rep_outlet_time", table_name="visits")
    op.drop_table("visits")
    op.drop_table("products")
    op.drop_index("ix_outlets_beat_id", table_name="outlets")
    op.drop_table("outlets")
    op.drop_table("beats")
    op.drop_index("ix_sales_reps_distributor_id", table_name="sales_reps")
    op.drop_table("sales_reps")
    op.drop_index("ix_distributors_region_code", table_name="distributors")
    op.drop_table("distributors")
