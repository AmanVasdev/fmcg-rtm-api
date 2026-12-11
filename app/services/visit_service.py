"""Store check-in service."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError, ErrorCode
from app.models.visit import Visit
from app.repositories.beat import BeatRepository
from app.repositories.outlet import OutletRepository
from app.repositories.sales_rep import SalesRepRepository
from app.repositories.visit import VisitRepository
from app.schemas.visit import CheckInRequest
from app.services.geofence import GeofenceValidator


class VisitService:
    """Records a rep's geofenced arrival at an assigned outlet."""

    def __init__(self, session: Session, geofence: GeofenceValidator) -> None:
        self._session = session
        self._geofence = geofence
        self._reps = SalesRepRepository(session)
        self._outlets = OutletRepository(session)
        self._beats = BeatRepository(session)
        self._visits = VisitRepository(session)

    def check_in(self, payload: CheckInRequest) -> Visit:
        with self._session.begin():
            rep = self._reps.get(payload.sales_rep_id)
            if rep is None:
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.REP_NOT_FOUND,
                    message=(f"Sales representative '{payload.sales_rep_id}' was not found."),
                )

            outlet = self._outlets.get(payload.outlet_id)
            if outlet is None:
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.OUTLET_NOT_FOUND,
                    message=f"Outlet '{payload.outlet_id}' was not found.",
                )

            beat = self._beats.get(outlet.beat_id)
            if beat is None:
                # Referential integrity makes this unreachable, but failing
                # explicitly keeps the service safe if data is ever corrupt.
                raise ApiError(
                    status_code=404,
                    code=ErrorCode.BEAT_NOT_FOUND,
                    message=f"Beat for outlet '{outlet.id}' was not found.",
                )

            if beat.sales_rep_id != payload.sales_rep_id:
                raise ApiError(
                    status_code=403,
                    code=ErrorCode.REP_NOT_ASSIGNED_TO_OUTLET,
                    message=(
                        f"Sales representative '{payload.sales_rep_id}' is not "
                        f"assigned to outlet '{outlet.id}' through a beat."
                    ),
                )

            distance = self._geofence.validate(
                submitted_lat=payload.lat,
                submitted_lng=payload.lng,
                outlet_lat=float(outlet.lat),
                outlet_lng=float(outlet.lng),
            )

            visit = Visit(
                sales_rep_id=payload.sales_rep_id,
                outlet_id=payload.outlet_id,
                lat=Decimal(str(payload.lat)),
                lng=Decimal(str(payload.lng)),
                distance_meters=Decimal(f"{distance:.2f}"),
            )
            self._visits.add(visit)

        return visit
