"""Daily beat plan endpoint."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.api.responses import ERROR_RESPONSES
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.beat_plan import BeatPlanResponse
from app.services.beat_planner import BeatPlannerService

router = APIRouter(tags=["Beat plan"])


@router.get(
    "/reps/{rep_id}/beat-plan",
    response_model=BeatPlanResponse,
    summary="Get a sales representative's daily beat plan",
    description=(
        "Returns the beat scheduled for the requested weekday together with its "
        "outlets, credit exposure and same-day visit status. When `lat`/`lng` are "
        "supplied, outlets are sorted nearest-to-farthest by Haversine distance."
    ),
    responses={
        404: ERROR_RESPONSES[404],
        422: ERROR_RESPONSES[422],
    },
)
def get_beat_plan(
    rep_id: str = Path(min_length=1, max_length=32),
    plan_date: date = Query(alias="date", description="Plan date in YYYY-MM-DD format."),
    lat: float | None = Query(
        default=None, ge=-90, le=90, description="Optional starting latitude."
    ),
    lng: float | None = Query(
        default=None, ge=-180, le=180, description="Optional starting longitude."
    ),
    session: Session = Depends(get_db),
) -> BeatPlanResponse:
    service = BeatPlannerService(session, get_settings().business_tz)
    return service.get_plan(rep_id, plan_date, lat, lng)
