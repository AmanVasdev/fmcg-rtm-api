"""Field sales representative."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.beat import Beat
    from app.models.distributor import Distributor
    from app.models.order import Order
    from app.models.visit import Visit


class SalesRep(Base):
    __tablename__ = "sales_reps"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    distributor_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("distributors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    distributor: Mapped[Distributor] = relationship(back_populates="sales_reps")
    beats: Mapped[list[Beat]] = relationship(
        back_populates="sales_rep",
        passive_deletes=True,
    )
    visits: Mapped[list[Visit]] = relationship(
        back_populates="sales_rep",
        passive_deletes=True,
    )
    orders: Mapped[list[Order]] = relationship(
        back_populates="sales_rep",
        passive_deletes=True,
    )
