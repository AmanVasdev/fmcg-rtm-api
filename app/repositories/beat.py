"""Beat data access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.beat import Beat
from app.models.enums import DayOfWeek


class BeatRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_for_rep_and_day(self, rep_id: str, day_of_week: DayOfWeek) -> Beat | None:
        """Fetch a rep's beat and its outlets in a fixed number of queries.

        ``selectinload`` issues one extra query for all outlets instead of one
        query per beat/outlet (no N+1).
        """
        statement = (
            select(Beat)
            .where(
                Beat.sales_rep_id == rep_id,
                Beat.day_of_week == day_of_week,
            )
            .options(selectinload(Beat.outlets))
        )
        return self._session.scalars(statement).one_or_none()

    def get(self, beat_id: str) -> Beat | None:
        return self._session.get(Beat, beat_id)
