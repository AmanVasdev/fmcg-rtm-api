"""Secondary order endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_RESPONSES
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.order import OrderCreateRequest, OrderResponse
from app.services.order_service import OrderService

router = APIRouter(tags=["Orders"])


@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=201,
    summary="Capture a secondary order",
    description=(
        "Creates a CONFIRMED order after checking same-day check-in, SKU stock "
        "and outlet credit exposure. Order creation, line items, stock deduction "
        "and the outlet due update commit in a single PostgreSQL transaction."
    ),
    responses={
        400: ERROR_RESPONSES[400],
        403: ERROR_RESPONSES[403],
        404: ERROR_RESPONSES[404],
        409: ERROR_RESPONSES[409],
        422: ERROR_RESPONSES[422],
    },
)
def create_order(
    payload: OrderCreateRequest,
    session: Session = Depends(get_db),
) -> OrderResponse:
    service = OrderService(session, get_settings().business_tz)
    order = service.place_order(payload)
    return OrderResponse.model_validate(order)
