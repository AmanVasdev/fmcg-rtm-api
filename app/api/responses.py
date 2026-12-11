"""Reusable OpenAPI response declarations."""

from __future__ import annotations

from app.schemas.common import ErrorResponse

_ERROR_MODEL = {"model": ErrorResponse}


def _response(description: str) -> dict[str, object]:
    return {**_ERROR_MODEL, "description": description}


ERROR_RESPONSES: dict[int, dict[str, object]] = {
    400: _response("Business rule violation (geofence, missing check-in, stock or credit)."),
    403: _response("Representative is not assigned to the outlet."),
    404: _response("Representative, outlet or beat not found."),
    409: _response("Database conflict."),
    422: _response("Request data failed validation."),
    500: _response("Unexpected server or database error."),
}
