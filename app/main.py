"""Application entry point."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.api.routes.health import router as health_router
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

OPENAPI_TAGS = [
    {"name": "Beat plan", "description": "Scheduled daily routes and outlets."},
    {"name": "Visits", "description": "Geofenced store check-ins."},
    {"name": "Orders", "description": "Transactional secondary orders."},
    {"name": "Health", "description": "Service and database health."},
]

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    summary="Route-to-market API for field sales representatives.",
    description=(
        "Powers daily beat plans, geofenced store check-ins and atomic secondary "
        "order placement for an FMCG distributor. Monetary values are stored as "
        "`NUMERIC` and rendered as JSON numbers. All error responses use "
        '`{"error", "message", "details"}`.'
    ),
    openapi_tags=OPENAPI_TAGS,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

register_exception_handlers(app)
app.include_router(health_router)
app.include_router(api_router)
