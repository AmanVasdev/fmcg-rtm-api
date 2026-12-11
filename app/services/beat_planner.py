"""Daily beat planning with optional distance sorting."""

from __future__ import annotations

from datetime import date as date_type
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError, ErrorCode
from app.models.enums import DayOfWeek
from app.models.outlet import Outlet
from app.repositories.beat import BeatRepository
from app.repositories.sales_rep import SalesRepRepository
from app.repositories.visit import VisitRepository
from app.schemas.beat_plan import BeatPlanBeat, BeatPlanOutlet, BeatPlanResponse
from app.utils.helpers import haversine_meters, local_day_bounds_utc, weekday_name


class BeatPlannerService:
    """Builds a rep's route for a date and optionally sorts it by distance."""

    def __init__(self, session: Session, business_tz: ZoneInfo) -> None:
        self._session = session
        self._business_tz = business_tz
        self._reps = SalesRepRepository(session)
        self._beats = BeatRepository(session)
        self._visits = VisitRepository(session)

    def get_plan(
        self,
        rep_id: str,
        requested_date: date_type,
        lat: float | None,
        lng: float | None,
    ) -> BeatPlanResponse:
        self._validate_origin(lat, lng)

        if self._reps.get(rep_id) is None:
            raise ApiError(
                status_code=404,
                code=ErrorCode.REP_NOT_FOUND,
                message=f"Sales representative '{rep_id}' was not found.",
            )

        day_of_week = DayOfWeek(weekday_name(requested_date))
        beat = self._beats.get_for_rep_and_day(rep_id, day_of_week)

        if beat is None:
            return BeatPlanResponse(
                date=requested_date,
                day_of_week=day_of_week,
                beat=None,
            )

        start_utc, end_utc = local_day_bounds_utc(requested_date, self._business_tz)
        outlet_ids = [outlet.id for outlet in beat.outlets]
        visited_ids = self._visits.visited_outlet_ids(
            rep_id=rep_id,
            start_utc=start_utc,
            end_utc=end_utc,
            outlet_ids=outlet_ids,
        )

        planned = [
            self._build_outlet(outlet, lat, lng, outlet.id in visited_ids)
            for outlet in beat.outlets
        ]
        planned.sort(
            key=lambda item: (
                item.distance_from_rep_meters is None,
                item.distance_from_rep_meters or 0.0,
                item.id,
            )
        )

        return BeatPlanResponse(
            date=requested_date,
            day_of_week=day_of_week,
            beat=BeatPlanBeat(id=beat.id, name=beat.name, outlets=planned),
        )

    @staticmethod
    def _validate_origin(lat: float | None, lng: float | None) -> None:
        if (lat is None) != (lng is None):
            raise ApiError(
                status_code=422,
                code=ErrorCode.INVALID_COORDINATES,
                message="lat and lng must be supplied together.",
            )
        if lat is not None and not -90 <= lat <= 90:
            raise ApiError(
                status_code=422,
                code=ErrorCode.INVALID_COORDINATES,
                message="lat must be between -90 and 90.",
            )
        if lng is not None and not -180 <= lng <= 180:
            raise ApiError(
                status_code=422,
                code=ErrorCode.INVALID_COORDINATES,
                message="lng must be between -180 and 180.",
            )

    @staticmethod
    def _build_outlet(
        outlet: Outlet,
        origin_lat: float | None,
        origin_lng: float | None,
        visited_today: bool,
    ) -> BeatPlanOutlet:
        outlet_lat = float(outlet.lat)
        outlet_lng = float(outlet.lng)

        distance: float | None = None
        if origin_lat is not None and origin_lng is not None:
            distance = round(haversine_meters(origin_lat, origin_lng, outlet_lat, outlet_lng), 2)

        return BeatPlanOutlet(
            id=outlet.id,
            name=outlet.name,
            lat=outlet_lat,
            lng=outlet_lng,
            distance_from_rep_meters=distance,
            credit_limit=outlet.credit_limit,
            current_due=outlet.current_due,
            visited_today=visited_today,
        )
