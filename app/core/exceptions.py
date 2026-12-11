"""Domain errors and stable machine-readable error codes."""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """Stable error codes returned to API clients."""

    REP_NOT_FOUND = "REP_NOT_FOUND"
    OUTLET_NOT_FOUND = "OUTLET_NOT_FOUND"
    BEAT_NOT_FOUND = "BEAT_NOT_FOUND"
    BEAT_NOT_SCHEDULED = "BEAT_NOT_SCHEDULED"
    REP_NOT_ASSIGNED_TO_OUTLET = "REP_NOT_ASSIGNED_TO_OUTLET"
    INVALID_COORDINATES = "INVALID_COORDINATES"
    GEOFENCE_VIOLATION = "GEOFENCE_VIOLATION"
    CHECK_IN_REQUIRED = "CHECK_IN_REQUIRED"
    SKU_NOT_FOUND = "SKU_NOT_FOUND"
    INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
    CREDIT_LIMIT_EXCEEDED = "CREDIT_LIMIT_EXCEEDED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    DATABASE_CONFLICT = "DATABASE_CONFLICT"
    DATABASE_ERROR = "DATABASE_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    HTTP_ERROR = "HTTP_ERROR"


class ApiError(Exception):
    """An expected, client-facing error.

    Route handlers never build error payloads themselves; they raise this
    exception and a single handler renders the consistent API shape.
    """

    def __init__(
        self,
        status_code: int,
        code: ErrorCode | str,
        message: str,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = str(code)
        self.message = message
        self.details = details
