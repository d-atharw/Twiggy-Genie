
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

import asyncio
import json

from sqlalchemy import select
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from starlette.concurrency import run_in_threadpool

from backend.app.database import SessionLocal
from backend.app.models import Order
from backend.app.orders import order_response

from backend.app.auth import (
    bearer_scheme,
    authenticate_token,
    unauthorized
)


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.placed_at.desc())
        .limit(20)
    ).all()

    return [order_response(order) for order in orders]


@router.get("/orders/{order_id}/events")
async def order_events(
    order_id: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
):
    if credentials is None:
        raise unauthorized()

    token = credentials.credentials

    def read_order():
        with SessionLocal() as db:
            user = authenticate_token(token, db)

            return track_order(
                db, user, order_id
            ).model_dump()

    first = await run_in_threadpool(read_order)

    async def events():
        current = first
        previous_status = None

        while True:
            if current["status"] != previous_status:

                yield "data: " + json.dumps(current) + "\n\n"

                previous_status = current["status"]

            if current["status"] in {
                "DELIVERED", "CANCELLED"
            }:
                break

            await asyncio.sleep(2)

            current = await run_in_threadpool(read_order)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )