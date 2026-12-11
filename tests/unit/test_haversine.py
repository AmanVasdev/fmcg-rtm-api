"""Haversine implementation unit tests."""

from __future__ import annotations

import pytest

from app.services.geofence import GeofenceValidator
from app.utils.helpers import haversine_meters


def test_zero_distance_for_identical_points() -> None:
    assert haversine_meters(28.7975, 76.1322, 28.7975, 76.1322) == pytest.approx(0.0)


def test_one_degree_of_latitude_is_about_111_km() -> None:
    distance = haversine_meters(0.0, 0.0, 1.0, 0.0)
    assert distance == pytest.approx(111_195, rel=0.001)


def test_delhi_to_mumbai_great_circle_distance() -> None:
    # Delhi (28.6139, 77.2090) to Mumbai (19.0760, 72.8777).
    distance = haversine_meters(28.6139, 77.2090, 19.0760, 72.8777)
    assert distance == pytest.approx(1_149_000, rel=0.02)


def test_distance_is_symmetric() -> None:
    forward = haversine_meters(28.7975, 76.1322, 28.8075, 76.1322)
    reverse = haversine_meters(28.8075, 76.1322, 28.7975, 76.1322)
    assert forward == pytest.approx(reverse)


def test_geofence_accepts_boundary_and_rejects_beyond() -> None:
    validator = GeofenceValidator(radius_meters=500)

    accepted = validator.validate(28.7980, 76.1325, 28.7975, 76.1322)
    assert accepted < 500

    with pytest.raises(Exception) as exc_info:
        validator.validate(28.8075, 76.1322, 28.7975, 76.1322)
    assert exc_info.value.code == "GEOFENCE_VIOLATION"
