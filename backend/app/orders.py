
import hashlib
import json
import secrets
import time

from fastapi import HTTPException
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from backend.app.models import (
    User, Cart, CartItem, Order, OrderConfirmation
)

from backend.app.cart import (
    get_cart,
    lock_user
)

from backend.app.order_schemas import (
    CartResponse,
    OrderPreview,
    OrderResponse,
    PlaceOrderResponse
)


CONFIRMATION_TTL = 300


def cart_fingerprint(
    user: User,
    cart: CartResponse
) -> str:

    payload = {
        "user_id": user.id,
        "city": user.city,
        "address": user.address,
        "lat": user.lat,
        "lng": user.lng,
        "diet": user.diet,
        "allergens": sorted(user.allergens),
        "cart": cart.model_dump(mode="json")
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode()
    ).hexdigest()


def validate_checkout(cart: CartResponse):
    if not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty"
        )

    if cart.issues:
        raise HTTPException(
            status_code=409,
            detail=cart.issues
        )


def issue_confirmation(
    db: Session,
    user: User,
    fingerprint: str,
    stage: int = 1
) -> OrderConfirmation:

    confirmation = OrderConfirmation(
        id=secrets.token_urlsafe(32),
        user_id=user.id,
        fingerprint=fingerprint,
        expires_at=int(time.time()) + CONFIRMATION_TTL,
        stage=stage,
        consumed=False
    )

    db.add(confirmation)

    return confirmation


def preview_order(
    db: Session,
    user: User
) -> OrderPreview:

    lock_user(db, user)

    cart = get_cart(db, user)

    validate_checkout(cart)

    confirmation = issue_confirmation(
        db,
        user,
        cart_fingerprint(user, cart)
    )

    db.commit()

    return OrderPreview(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        cart=cart
    )


def order_status(order: Order) -> str:

    if order.cancelled_at is not None:
        return "CANCELLED"

    elapsed = time.time() - order.placed_at

    if elapsed < 15:
        return "PLACED"

    if elapsed < 30:
        return "ACCEPTED"

    if elapsed < 60:
        return "PREPARING"

    if elapsed < 120:
        return "OUT_FOR_DELIVERY"

    return "DELIVERED"


def order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        order_id=order.id,
        status=order_status(order),
        items=order.items,
        total=order.total,
        address=order.address,
        placed_at=order.placed_at
    )


def place_order(
    db: Session,
    user: User,
    confirmation_id: str
) -> PlaceOrderResponse:

    lock_user(db, user)

    confirmation = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id
        )
    )

    if confirmation is None:
        raise HTTPException(
            status_code=403,
            detail="Invalid confirmation ID"
        )

    if confirmation.consumed:
        raise HTTPException(
            status_code=409,
            detail="Confirmation already used"
        )

    if confirmation.expires_at <= int(time.time()):
        raise HTTPException(
            status_code=409,
            detail="Confirmation expired"
        )

    cart = get_cart(db, user)

    validate_checkout(cart)

    if confirmation.fingerprint != cart_fingerprint(
        user, cart
    ):
        raise HTTPException(
            status_code=409,
            detail="Cart or profile changed. Preview again."
        )

    # Extra confirmation for expensive orders.
    if cart.total > 2000 and confirmation.stage == 1:

        second = issue_confirmation(
            db,
            user,
            confirmation.fingerprint,
            stage=2
        )

        confirmation.consumed = True

        db.commit()

        return PlaceOrderResponse(
            status="RECONFIRM_REQUIRED",
            message=(
                "Order exceeds Rs. 2000. "
                "Request additional user confirmation."
            ),
            confirmation_id=second.id,
            expires_at=second.expires_at
        )

    order = Order(
        user_id=user.id,
        items=[
            item.model_dump(mode="json")
            for item in cart.items
        ],
        total=cart.total,
        address=user.address,
        placed_at=int(time.time()),
        cancelled_at=None
    )

    db.add(order)

    confirmation.consumed = True

    db.execute(
        delete(CartItem).where(
            CartItem.user_id == user.id
        )
    )

    saved_cart = db.get(Cart, user.id)

    saved_cart.version += 1
    saved_cart.spending_limit = None

    db.commit()
    db.refresh(order)

    return PlaceOrderResponse(
        status="PLACED",
        message="Order placed successfully",
        order_id=order.id,
        order=order_response(order)
    )


def find_user_order(
    db: Session,
    user: User,
    order_id: str
) -> Order:

    order = db.scalar(
        select(Order).where(
            Order.id == order_id,
            Order.user_id == user.id
        )
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order


def track_order(
    db: Session,
    user: User,
    order_id: str
) -> OrderResponse:

    order = find_user_order(
        db, user, order_id
    )

    return order_response(order)


def cancel_order(
    db: Session,
    user: User,
    order_id: str
) -> OrderResponse:

    lock_user(db, user)

    order = find_user_order(db, user, order_id)

    status = order_status(order)

    if status == "CANCELLED":
        return order_response(order)

    if status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(
            status_code=409,
            detail="Order can no longer be cancelled"
        )

    order.cancelled_at = int(time.time())

    db.commit()

    return order_response(order)
