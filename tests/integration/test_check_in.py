"""Store check-in integration tests."""

from __future__ import annotations

from tests.factories import create_scenario, visit_count


def _check_in(
    client,
    *,
    rep_id: str = "rep_test",
    outlet_id: str = "outlet_near",
    lat: float = 28.7975,
    lng: float = 76.1322,
):
    return client.post(
        "/api/v1/visits/check-in",
        json={
            "sales_rep_id": rep_id,
            "outlet_id": outlet_id,
            "lat": lat,
            "lng": lng,
        },
    )


def test_successful_check_in_is_persisted(client, db) -> None:
    create_scenario(db)

    response = _check_in(client)

    assert response.status_code == 201
    body = response.json()
    assert body["sales_rep_id"] == "rep_test"
    assert body["outlet_id"] == "outlet_near"
    assert body["distance_meters"] == 0.0
    assert body["checked_in_at"].endswith("Z")
    assert visit_count() == 1


def test_check_in_inside_radius_but_not_exact_is_accepted(client, db) -> None:
    create_scenario(db)

    # ~167 m north of the registered outlet.
    response = _check_in(client, lat=28.7990, lng=76.1322)

    assert response.status_code == 201
    assert 150 < response.json()["distance_meters"] < 180


def test_check_in_beyond_500_metres_is_rejected(client, db) -> None:
    create_scenario(db)

    # ~1,112 m north of the registered outlet.
    response = _check_in(client, lat=28.8075, lng=76.1322)

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "GEOFENCE_VIOLATION"
    assert body["details"]["distance_meters"] > 500
    assert visit_count() == 0


def test_rep_not_assigned_to_outlet_is_rejected(client, db) -> None:
    create_scenario(db)

    response = _check_in(client, rep_id="rep_other")

    assert response.status_code == 403
    assert response.json()["error"] == "REP_NOT_ASSIGNED_TO_OUTLET"
    assert visit_count() == 0


def test_unknown_rep_returns_404(client, db) -> None:
    create_scenario(db)

    response = _check_in(client, rep_id="ghost")

    assert response.status_code == 404
    assert response.json()["error"] == "REP_NOT_FOUND"


def test_unknown_outlet_returns_404(client, db) -> None:
    create_scenario(db)

    response = _check_in(client, outlet_id="ghost")

    assert response.status_code == 404
    assert response.json()["error"] == "OUTLET_NOT_FOUND"


def test_invalid_coordinates_are_rejected(client, db) -> None:
    create_scenario(db)

    response = _check_in(client, lat=95.0)

    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "VALIDATION_ERROR"
    assert visit_count() == 0
