"""Versioned API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import orders, reps, visits

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(reps.router)
api_router.include_router(visits.router)
api_router.include_router(orders.router)
