"""Visit data access."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.visit import Visit


class VisitRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def exists_for_window(
        self,
        rep_id: str,
        outlet_id: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> bool:
        """Whether the rep checked into the outlet inside the given UTC window."""
        statement = (
            select(Visit.id)
            .where(
                Visit.sales_rep_id == rep_id,
                Visit.outlet_id == outlet_id,
                Visit.checked_in_at >= start_utc,
                Visit.checked_in_at < end_utc,
            )
            .limit(1)
        )
        return self._session.scalar(statement) is not None

    def visited_outlet_ids(
        self,
        rep_id: str,
        start_utc: datetime,
        end_utc: datetime,
        outlet_ids: Sequence[str],
    ) -> set[str]:
        """Return the subset of outlets the rep visited in one batched query."""
        if not outlet_ids:
            return set()

        statement = select(Visit.outlet_id).where(
            Visit.sales_rep_id == rep_id,
            Visit.checked_in_at >= start_utc,
            Visit.checked_in_at < end_utc,
            Visit.outlet_id.in_(outlet_ids),
        )
        return set(self._session.scalars(statement).all())

    def add(self, visit: Visit) -> Visit:
        self._session.add(visit)
        return visit
