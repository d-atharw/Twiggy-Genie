
from fastapi import HTTPException
from sqlalchemy import select, update, delete
from sqlalchemy.orm import Session

from backend.app.models import (
    User, Restaurant, Dish, Cart, CartItem
)

from backend.app.guardrails import dish_violation
from backend.app.commerce import (
    haversine_distance,
    delivery_eta_minutes
)

from backend.app.order_schemas import (
    CartUpdate,
    CartLine,
    CartResponse
)


def lock_user(db: Session, user: User):
    # Serialize cart and order mutations for this user.
    db.execute(
        update(User)
        .where(User.id == user.id)
        .values(budget=User.budget)
    )

    db.refresh(user)


def get_cart(db: Session, user: User) -> CartResponse:
    cart = db.get(Cart, user.id)

    budget = user.budget

    if cart and cart.spending_limit is not None:
        budget = min(budget, cart.spending_limit)

    query = (
        select(CartItem, Dish, Restaurant)
        .select_from(CartItem)
        .join(Dish, Dish.id == CartItem.dish_id)
        .join(
            Restaurant,
            Restaurant.id == Dish.restaurant_id
        )
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.dish_id)
    )

    items = []
    issues = []

    for item, dish, restaurant in db.execute(query):

        violation = dish_violation(
            user, dish, restaurant
        )

        if violation:
            issues.append(f"{dish.name}: {violation}")

        distance = haversine_distance(
            user.lat,
            user.lng,
            restaurant.lat,
            restaurant.lng
        )

        items.append(
            CartLine(
                dish_id=dish.id,
                restaurant_id=restaurant.id,
                name=dish.name,
                quantity=item.quantity,
                unit_price=dish.price,
                line_total=dish.price * item.quantity,
                eta_minutes=delivery_eta_minutes(
                    dish.prep_minutes,
                    distance
                ),
                veg_type=dish.veg_type,
                allergens=dish.allergens
            )
        )

    total = sum(item.line_total for item in items)

    if total > budget:
        issues.append(
            f"Cart total exceeds budget of Rs. {budget}"
        )

    return CartResponse(
        items=items,
        total=total,
        budget=budget,
        version=cart.version if cart else 0,
        issues=issues,
        requires_additional_confirmation=total > 2000
    )


def update_cart(
    db: Session,
    user: User,
    request: CartUpdate
) -> CartResponse:

    lock_user(db, user)

    cart = db.get(Cart, user.id)

    if cart is None:
        cart = Cart(user_id=user.id, version=0)
        db.add(cart)
        db.flush()

    if request.action == "clear":
        db.execute(
            delete(CartItem).where(
                CartItem.user_id == user.id
            )
        )

        cart.spending_limit = None
        cart.version += 1

        db.commit()

        return get_cart(db, user)

    if request.max_total is not None:
        cart.spending_limit = min(
            cart.spending_limit
            if cart.spending_limit is not None
            else request.max_total,
            request.max_total
        )

    item = db.get(
        CartItem,
        (user.id, request.dish_id)
    )

    old_quantity = item.quantity if item else 0

    if request.action == "add":
        new_quantity = old_quantity + request.quantity

    elif request.action == "set":
        new_quantity = request.quantity

    else:
        new_quantity = 0

    if new_quantity > 99:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail="Maximum quantity is 99"
        )

    if new_quantity > old_quantity:
        dish = db.get(Dish, request.dish_id)

        if dish is None:
            db.rollback()

            raise HTTPException(
                status_code=404,
                detail="Dish not found"
            )

        restaurant = db.get(
            Restaurant,
            dish.restaurant_id
        )

        violation = dish_violation(
            user, dish, restaurant
        )

        if violation:
            db.rollback()

            raise HTTPException(
                status_code=409,
                detail=violation
            )

    if new_quantity == 0:
        if item:
            db.delete(item)

    elif item:
        item.quantity = new_quantity

    else:
        db.add(
            CartItem(
                user_id=user.id,
                dish_id=request.dish_id,
                quantity=new_quantity
            )
        )

    cart.version += 1

    db.flush()

    result = get_cart(db, user)

    if new_quantity > old_quantity and result.issues:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail={
                "code": "CART_CONSTRAINT",
                "issues": result.issues,
                "attempted_total": result.total,
                "requires_additional_confirmation": (
                    result.requires_additional_confirmation
                )
            }
        )

    db.commit()

    return result
