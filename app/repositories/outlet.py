"""Outlet data access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outlet import Outlet


class OutletRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, outlet_id: str) -> Outlet | None:
        return self._session.get(Outlet, outlet_id)

    def get_for_update(self, outlet_id: str) -> Outlet | None:
        """Lock the outlet row until the surrounding transaction finishes.

        Locking the outlet serialises every concurrent order for the same
        store, which is what makes the credit-limit check safe under load.
        """
        statement = select(Outlet).where(Outlet.id == outlet_id).with_for_update()
        return self._session.scalars(statement).one_or_none()
