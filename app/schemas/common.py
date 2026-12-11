"""Schemas shared across endpoints."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, PlainSerializer

# Money is calculated and stored as Decimal; JSON renders it as a number with
# two decimal places so clients do not have to parse decimal strings.
MoneyOut = Annotated[
    Decimal,
    PlainSerializer(lambda value: float(value), return_type=float, when_used="json"),
]


class ErrorResponse(BaseModel):
    """Uniform error envelope returned by every failure path."""

    error: str
    message: str
    details: Any | None = None


class HealthResponse(BaseModel):
    status: str
    database: str
    version: str
