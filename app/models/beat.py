"""Weekly beat (route) assigned to a sales representative."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Enum as SaEnum
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import DayOfWeek

if TYPE_CHECKING:
    from app.models.outlet import Outlet
    from app.models.sales_rep import SalesRep


class Beat(Base):
    __tablename__ = "beats"
    __table_args__ = (
        # A rep follows at most one route on a given weekday. This makes the
        # "the beat assigned for that day" contract unambiguous.
        UniqueConstraint("sales_rep_id", "day_of_week", name="uq_beats_rep_day"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    sales_rep_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("sales_reps.id", ondelete="RESTRICT"),
        nullable=False,
    )
    day_of_week: Mapped[DayOfWeek] = mapped_column(
        SaEnum(
            DayOfWeek,
            name="day_of_week",
            native_enum=False,
            length=9,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )

    sales_rep: Mapped[SalesRep] = relationship(back_populates="beats")
    outlets: Mapped[list[Outlet]] = relationship(
        back_populates="beat",
        passive_deletes=True,
        order_by="Outlet.id",
    )
