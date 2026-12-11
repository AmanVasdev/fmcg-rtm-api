"""Geofence validation using the Haversine formula."""

from __future__ import annotations

from app.core.exceptions import ApiError, ErrorCode
from app.utils.helpers import haversine_meters


class GeofenceValidator:
    """Validates that a submitted position is close enough to an outlet."""

    def __init__(self, radius_meters: float) -> None:
        if radius_meters <= 0:
            raise ValueError("radius_meters must be positive")
        self._radius_meters = radius_meters

    @property
    def radius_meters(self) -> float:
        return self._radius_meters

    def distance_meters(
        self,
        submitted_lat: float,
        submitted_lng: float,
        outlet_lat: float,
        outlet_lng: float,
    ) -> float:
        return haversine_meters(submitted_lat, submitted_lng, outlet_lat, outlet_lng)

    def validate(
        self,
        submitted_lat: float,
        submitted_lng: float,
        outlet_lat: float,
        outlet_lng: float,
    ) -> float:
        """Return the distance, or raise a 400 when outside the geofence."""
        distance = self.distance_meters(submitted_lat, submitted_lng, outlet_lat, outlet_lng)
        if distance > self._radius_meters:
            raise ApiError(
                status_code=400,
                code=ErrorCode.GEOFENCE_VIOLATION,
                message=(
                    f"Check-in rejected: submitted position is {distance:.1f} m "
                    f"from the outlet; the allowed radius is "
                    f"{self._radius_meters:.1f} m."
                ),
                details={
                    "distance_meters": round(distance, 2),
                    "allowed_radius_meters": self._radius_meters,
                },
            )
        return distance
