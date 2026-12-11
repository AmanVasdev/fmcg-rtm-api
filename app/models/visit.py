"""Store visit / check-in event."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.utils.helpers import new_id, utc_now

if TYPE_CHECKING:
    from app.models.outlet import Outlet
    from app.models.sales_rep import SalesRep


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (
        # Supports "has this rep checked in at this outlet today?" without a scan.
        Index("ix_visits_rep_outlet_time", "sales_rep_id", "outlet_id", "checked_in_at"),
        # Supports "which outlets has this rep visited on this date?" for beat plans.
        Index("ix_visits_rep_time", "sales_rep_id", "checked_in_at"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("visit"))
    sales_rep_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("sales_reps.id", ondelete="RESTRICT"),
        nullable=False,
    )
    outlet_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("outlets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    distance_meters: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    sales_rep: Mapped[SalesRep] = relationship(back_populates="visits")
    outlet: Mapped[Outlet] = relationship(back_populates="visits")
