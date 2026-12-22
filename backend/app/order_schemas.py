
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class CartUpdate(BaseModel):
    dish_id: str | None = None

    quantity: int = Field(default=1, ge=0, le=99)

    action: Literal[
        "add", "set", "remove", "clear"
    ] = "add"

    max_total: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_action(self):
        if self.action != "clear" and not self.dish_id:
            raise ValueError("dish_id is required")

        if self.action == "add" and self.quantity == 0:
            raise ValueError("Quantity must be greater than zero")

        return self


class CartLine(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int
    eta_minutes: int
    veg_type: str
    allergens: list[str]


class CartResponse(BaseModel):
    items: list[CartLine]
    total: int
    budget: int
    version: int
    issues: list[str]
    requires_additional_confirmation: bool


class OrderPreview(BaseModel):
    confirmation_id: str
    expires_at: int
    cart: CartResponse


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(
        min_length=1, max_length=64
    )


class OrderResponse(BaseModel):
    order_id: str
    status: str
    items: list[CartLine]
    total: int
    address: str
    placed_at: int


class PlaceOrderResponse(BaseModel):
    status: Literal["PLACED", "RECONFIRM_REQUIRED"]
    message: str
    order_id: str | None = None
    order: OrderResponse | None = None
    confirmation_id: str | None = None
    expires_at: int | None = None
