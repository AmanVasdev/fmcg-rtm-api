"""Store check-in endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_geofence_validator
from app.api.responses import ERROR_RESPONSES
from app.db.session import get_db
from app.schemas.visit import CheckInRequest, VisitResponse
from app.services.geofence import GeofenceValidator
from app.services.visit_service import VisitService

router = APIRouter(tags=["Visits"])


@router.post(
    "/visits/check-in",
    response_model=VisitResponse,
    status_code=201,
    summary="Check a sales representative into an outlet",
    description=(
        "Validates that the rep is assigned to the outlet through a beat and that "
        "the submitted position is within the configured geofence (500 m by "
        "default), then records the visit."
    ),
    responses={
        400: ERROR_RESPONSES[400],
        403: ERROR_RESPONSES[403],
        404: ERROR_RESPONSES[404],
        422: ERROR_RESPONSES[422],
    },
)
def check_in(
    payload: CheckInRequest,
    session: Session = Depends(get_db),
    geofence: GeofenceValidator = Depends(get_geofence_validator),
) -> VisitResponse:
    visit = VisitService(session, geofence).check_in(payload)
    return VisitResponse.model_validate(visit)
