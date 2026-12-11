"""Shared, dependency-free helper functions."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from math import asin, cos, radians, sin, sqrt
from uuid import uuid4
from zoneinfo import ZoneInfo

EARTH_RADIUS_METERS = 6_371_000.0
_WEEKDAYS = (
    "MONDAY",
    "TUESDAY",
    "WEDNESDAY",
    "THURSDAY",
    "FRIDAY",
    "SATURDAY",
    "SUNDAY",
)


def new_id(prefix: str) -> str:
    """Create a readable, collision-resistant identifier such as ``order_...``."""
    return f"{prefix}_{uuid4().hex}"


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS-84 points, in metres.

    Implemented directly from the Haversine formula; no GIS dependency is used.
    The mean Earth radius (6,371 km) is accurate enough for store-level
    geofencing and is documented as an assumption.
    """
    phi1 = radians(lat1)
    phi2 = radians(lat2)
    delta_phi = radians(lat2 - lat1)
    delta_lambda = radians(lng2 - lng1)

    a = sin(delta_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(delta_lambda / 2) ** 2
    a = min(1.0, max(0.0, a))  # guard against floating-point drift
    return 2 * EARTH_RADIUS_METERS * asin(sqrt(a))


def weekday_name(value: date) -> str:
    """Return the uppercase English weekday for a date (Monday = 0)."""
    return _WEEKDAYS[value.weekday()]


def local_day_bounds_utc(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """Return the UTC half-open interval covering ``day`` in a local timezone."""
    start_local = datetime.combine(day, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def utc_now() -> datetime:
    """Timezone-aware current timestamp."""
    return datetime.now(UTC)


def money(value: Decimal | float) -> Decimal:
    """Normalise a monetary value to two decimal places."""
    return Decimal(value).quantize(Decimal("0.01"))
