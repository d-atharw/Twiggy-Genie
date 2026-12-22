
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User
from backend.app.auth import get_current_user

from backend.app.cart import get_cart, update_cart

from backend.app.orders import (
    preview_order,
    place_order,
    track_order,
    cancel_order
)

from backend.app.order_schemas import (
    CartUpdate,
    CartResponse,
    OrderPreview,
    PlaceOrderRequest,
    PlaceOrderResponse,
    OrderResponse
)


router = APIRouter(
    prefix="/api",
    tags=["Cart and Orders"]
)


@router.get("/cart", response_model=CartResponse)
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return get_cart(db, user)


@router.post("/cart/items", response_model=CartResponse)
def modify_cart(
    request: CartUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return update_cart(db, user, request)


@router.post("/orders/preview", response_model=OrderPreview)
def create_preview(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return preview_order(db, user)


@router.post("/orders/place", response_model=PlaceOrderResponse)
def create_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return place_order(
        db,
        user,
        request.confirmation_id
    )


@router.get(
    "/orders/{order_id}",
    response_model=OrderResponse
)
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return track_order(db, user, order_id)


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderResponse
)
def cancel(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return cancel_order(db, user, order_id)
