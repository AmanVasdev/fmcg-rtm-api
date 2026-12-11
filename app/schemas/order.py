"""Schemas for secondary order placement."""

from __future__ import annotations

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import OrderStatus
from app.schemas.common import MoneyOut

MAX_ORDER_LINES = 100
MAX_LINE_QTY = 100_000


class OrderItemRequest(BaseModel):
    sku_code: str = Field(min_length=1, max_length=50)
    qty: int = Field(gt=0, le=MAX_LINE_QTY)

    @field_validator("sku_code")
    @classmethod
    def _strip_sku(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("sku_code must not be blank")
        return cleaned


class OrderCreateRequest(BaseModel):
    sales_rep_id: str = Field(min_length=1, max_length=32)
    outlet_id: str = Field(min_length=1, max_length=32)
    items: list[OrderItemRequest] = Field(min_length=1, max_length=MAX_ORDER_LINES)

    @model_validator(mode="after")
    def _consolidate_duplicate_skus(self) -> Self:
        """Merge repeated SKU lines so quantities cannot bypass stock checks."""
        merged: dict[str, int] = {}
        for item in self.items:
            merged[item.sku_code] = merged.get(item.sku_code, 0) + item.qty

        if any(qty > MAX_LINE_QTY for qty in merged.values()):
            raise ValueError(f"Consolidated quantity per SKU must not exceed {MAX_LINE_QTY}")

        self.items = [OrderItemRequest(sku_code=sku, qty=qty) for sku, qty in merged.items()]
        return self


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sku_code: str
    qty: int
    unit_price: MoneyOut


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    outlet_id: str
    sales_rep_id: str
    status: OrderStatus
    total_amount: MoneyOut
    created_at: datetime
    items: list[OrderItemResponse]
