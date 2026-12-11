"""Distributor aggregate root."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.product import Product
    from app.models.sales_rep import SalesRep


class Distributor(Base):
    __tablename__ = "distributors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    region_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    sales_reps: Mapped[list[SalesRep]] = relationship(
        back_populates="distributor",
        passive_deletes=True,
    )
    products: Mapped[list[Product]] = relationship(
        back_populates="distributor",
        passive_deletes=True,
    )
