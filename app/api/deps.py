"""FastAPI dependency providers."""

from __future__ import annotations

from app.core.config import get_settings
from app.services.geofence import GeofenceValidator


def get_geofence_validator() -> GeofenceValidator:
    """Build the geofence validator from configuration (500 m by default)."""
    return GeofenceValidator(get_settings().geofence_radius_meters)
