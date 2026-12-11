"""Product (SKU) data access."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product


class ProductRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_by_skus(self, distributor_id: str, sku_codes: Sequence[str]) -> list[Product]:
        """Fetch and lock the requested SKUs in a deterministic order.

        A single ``IN`` query avoids N+1 lookups. Ordering by ``sku_code`` gives
        every transaction the same lock order, which prevents deadlocks between
        concurrent orders that share products.
        """
        if not sku_codes:
            return []

        statement = (
            select(Product)
            .where(
                Product.distributor_id == distributor_id,
                Product.sku_code.in_(sku_codes),
            )
            .order_by(Product.sku_code)
            .with_for_update()
        )
        return list(self._session.scalars(statement).all())
