"""Daily beat plan integration tests."""

from __future__ import annotations

from datetime import date

from app.models.enums import DayOfWeek
from app.utils.helpers import weekday_name
from tests.factories import create_scenario, today_local

MONDAY = "2026-12-14"


def test_outlets_are_sorted_nearest_to_farthest(client, db) -> None:
    create_scenario(db, day=DayOfWeek.MONDAY)

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": MONDAY, "lat": 28.7975, "lng": 76.1322},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["date"] == MONDAY
    assert body["day_of_week"] == "MONDAY"
    assert body["beat"]["id"] == "beat_test"

    outlets = body["beat"]["outlets"]
    assert [outlet["id"] for outlet in outlets] == [
        "outlet_near",
        "outlet_mid",
        "outlet_far",
    ]
    distances = [outlet["distance_from_rep_meters"] for outlet in outlets]
    assert distances[0] == 0.0
    assert 1_100 < distances[1] < 1_120
    assert 2_210 < distances[2] < 2_240
    assert distances == sorted(distances)
    assert all(outlet["visited_today"] is False for outlet in outlets)


def test_without_origin_coordinates_no_distances_are_fabricated(client, db) -> None:
    create_scenario(db, day=DayOfWeek.MONDAY)

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": MONDAY},
    )

    assert response.status_code == 200
    outlets = response.json()["beat"]["outlets"]
    assert len(outlets) == 3
    assert all(outlet["distance_from_rep_meters"] is None for outlet in outlets)
    # Deterministic fallback ordering by id.
    assert [outlet["id"] for outlet in outlets] == sorted(outlet["id"] for outlet in outlets)


def test_visited_today_reflects_same_day_check_in(client, db) -> None:
    today = today_local()
    create_scenario(db, day=DayOfWeek(weekday_name(today)))

    check_in = client.post(
        "/api/v1/visits/check-in",
        json={
            "sales_rep_id": "rep_test",
            "outlet_id": "outlet_near",
            "lat": 28.7975,
            "lng": 76.1322,
        },
    )
    assert check_in.status_code == 201

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": today.isoformat()},
    )

    assert response.status_code == 200
    visited = {
        outlet["id"]: outlet["visited_today"] for outlet in response.json()["beat"]["outlets"]
    }
    assert visited == {
        "outlet_near": True,
        "outlet_mid": False,
        "outlet_far": False,
    }


def test_unknown_representative_returns_404(client) -> None:
    response = client.get(
        "/api/v1/reps/does-not-exist/beat-plan",
        params={"date": MONDAY},
    )

    assert response.status_code == 404
    assert response.json()["error"] == "REP_NOT_FOUND"


def test_no_beat_scheduled_returns_empty_beat_payload(client, db) -> None:
    create_scenario(db, with_beat=False)

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": MONDAY},
    )

    assert response.status_code == 200
    assert response.json() == {
        "date": MONDAY,
        "day_of_week": "MONDAY",
        "beat": None,
    }


def test_partial_origin_coordinates_are_rejected(client, db) -> None:
    create_scenario(db, day=DayOfWeek.MONDAY)

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": MONDAY, "lat": 28.7975},
    )

    assert response.status_code == 422
    assert response.json()["error"] == "INVALID_COORDINATES"


def test_date_is_required(client, db) -> None:
    create_scenario(db, day=DayOfWeek.MONDAY)

    response = client.get("/api/v1/reps/rep_test/beat-plan")

    assert response.status_code == 422
    assert response.json()["error"] == "VALIDATION_ERROR"


def test_date_determines_weekday(client, db) -> None:
    create_scenario(db, day=DayOfWeek.TUESDAY)

    response = client.get(
        "/api/v1/reps/rep_test/beat-plan",
        params={"date": date(2026, 12, 15).isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["day_of_week"] == "TUESDAY"
    assert response.json()["beat"]["id"] == "beat_test"
