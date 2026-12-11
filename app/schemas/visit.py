"""Schemas for store check-in."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CheckInRequest(BaseModel):
    sales_rep_id: str = Field(min_length=1, max_length=32)
    outlet_id: str = Field(min_length=1, max_length=32)
    lat: float = Field(ge=-90, le=90, description="Submitted latitude (WGS-84).")
    lng: float = Field(ge=-180, le=180, description="Submitted longitude (WGS-84).")


class VisitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sales_rep_id: str
    outlet_id: str
    lat: float
    lng: float
    distance_meters: float
    checked_in_at: datetime
