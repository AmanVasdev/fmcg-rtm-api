"""Schemas for the daily beat plan endpoint."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.models.enums import DayOfWeek
from app.schemas.common import MoneyOut


class BeatPlanOutlet(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    distance_from_rep_meters: float | None = None
    credit_limit: MoneyOut
    current_due: MoneyOut
    visited_today: bool


class BeatPlanBeat(BaseModel):
    id: str
    name: str
    outlets: list[BeatPlanOutlet]


class BeatPlanResponse(BaseModel):
    date: date
    day_of_week: DayOfWeek
    beat: BeatPlanBeat | None
