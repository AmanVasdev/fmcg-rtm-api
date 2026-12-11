"""Sales representative data access."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.sales_rep import SalesRep


class SalesRepRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, rep_id: str) -> SalesRep | None:
        return self._session.get(SalesRep, rep_id)
