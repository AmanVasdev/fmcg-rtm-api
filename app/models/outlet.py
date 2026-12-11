"""Retail outlet (kirana store) belonging to a beat."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.beat import Beat
    from app.models.order import Order
    from app.models.visit import Visit


class Outlet(Base):
    __tablename__ = "outlets"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="ck_outlets_lat_range"),
        CheckConstraint("lng BETWEEN -180 AND 180", name="ck_outlets_lng_range"),
        CheckConstraint("credit_limit >= 0", name="ck_outlets_credit_limit_non_negative"),
        CheckConstraint("current_due >= 0", name="ck_outlets_current_due_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    beat_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("beats.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    current_due: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )

    beat: Mapped[Beat] = relationship(back_populates="outlets")
    visits: Mapped[list[Visit]] = relationship(
        back_populates="outlet",
        passive_deletes=True,
    )
    orders: Mapped[list[Order]] = relationship(
        back_populates="outlet",
        passive_deletes=True,
    )
