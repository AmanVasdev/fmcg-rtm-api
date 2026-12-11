"""Liveness/readiness endpoint."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.common import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application and database health",
    responses={503: {"description": "Database is unavailable."}},
)
def health(session: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check failed: database unavailable")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "unavailable",
                "version": settings.app_version,
            },
        )

    return HealthResponse(
        status="ok",
        database="ok",
        version=settings.app_version,
    )
