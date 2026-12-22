
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import User, Restaurant, Dish
from backend.app.guardrails import (
    dish_violation,
    diet_allows,
    conflicting_allergens
)
from backend.app.commerce_schemas import (
    SearchFilters,
    DishResult,
    RestaurantResult,
    SearchResult,
    MenuResult
)


def haversine_distance(lat1, lng1, lat2, lng2):
    earth_radius = 6371

    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 2 * earth_radius * math.asin(math.sqrt(a))


def delivery_eta_minutes(
    prep_minutes: int,
    distance_km: float
) -> int:
    road_distance = distance_km * 1.25

    travel_minutes = max(
        1,
        math.ceil(road_distance / 25 * 60)
    )

    return prep_minutes + travel_minutes


def effective_price_limit(
    user: User,
    filters: SearchFilters
) -> int:
    if filters.max_price is None:
        return user.budget

    return min(user.budget, filters.max_price)


def to_dish_result(
    dish: Dish,
    distance: float
) -> DishResult:
    return DishResult(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
        eta_minutes=delivery_eta_minutes(
            dish.prep_minutes,
            distance
        )
    )


def matches_filters(
    user: User,
    restaurant: Restaurant,
    dish: Dish,
    filters: SearchFilters,
    distance: float
) -> bool:

    if dish_violation(user, dish, restaurant):
        return False

    if filters.diet and not diet_allows(
        dish, filters.diet
    ):
        return False

    if conflicting_allergens(
        dish, filters.exclude_allergens
    ):
        return False

    if dish.price > effective_price_limit(user, filters):
        return False

    if filters.cuisine:
        if filters.cuisine.casefold() not in restaurant.cuisine.casefold():
            return False

    if filters.query:
        query = filters.query.strip().casefold()

        searchable = (
            f"{restaurant.name} "
            f"{restaurant.cuisine} "
            f"{dish.name}"
        ).casefold()

        if query not in searchable:
            return False

    if filters.min_rating is not None:
        if restaurant.rating < filters.min_rating:
            return False

    if filters.min_dish_rating is not None:
        if dish.rating < filters.min_dish_rating:
            return False

    if filters.min_spice is not None:
        if dish.spice_level < filters.min_spice:
            return False

    if filters.max_spice is not None:
        if dish.spice_level > filters.max_spice:
            return False

    eta = delivery_eta_minutes(
        dish.prep_minutes,
        distance
    )

    if filters.max_eta_minutes is not None:
        if eta > filters.max_eta_minutes:
            return False

    return True


def search_restaurants(
    db: Session,
    user: User,
    filters: SearchFilters
) -> SearchResult:

    query = (
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == user.city,
            Restaurant.is_open.is_(True)
        )
    )

    grouped = {}

    for restaurant, dish in db.execute(query):
        distance = haversine_distance(
            user.lat,
            user.lng,
            restaurant.lat,
            restaurant.lng
        )

        if not matches_filters(
            user, restaurant, dish, filters, distance
        ):
            continue

        if restaurant.id not in grouped:
            grouped[restaurant.id] = {
                "restaurant": restaurant,
                "distance": distance,
                "dishes": []
            }

        grouped[restaurant.id]["dishes"].append(
            to_dish_result(dish, distance)
        )

    results = []

    for group in grouped.values():
        restaurant = group["restaurant"]
        dishes = group["dishes"]

        dishes.sort(
            key=lambda d: (
                -d.rating,
                d.eta_minutes,
                d.price
            )
        )

        results.append(
            RestaurantResult(
                id=restaurant.id,
                name=restaurant.name,
                city=restaurant.city,
                cuisine=restaurant.cuisine,
                rating=restaurant.rating,
                is_open=restaurant.is_open,
                distance_km=round(group["distance"], 2),
                min_price=min(d.price for d in dishes),
                min_eta_minutes=min(
                    d.eta_minutes for d in dishes
                ),
                matching_dish_count=len(dishes),
                dishes=dishes[:5]
            )
        )

    results.sort(
        key=lambda r: (
            r.min_eta_minutes,
            -r.rating,
            r.min_price
        )
    )

    results = results[:filters.limit]

    return SearchResult(
        effective_price_limit=effective_price_limit(
            user, filters
        ),
        count=len(results),
        restaurants=results
    )


def get_filtered_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    filters: SearchFilters | None = None
) -> MenuResult:

    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None or restaurant.city != user.city:
        raise LookupError("Restaurant not found in delivery city")

    filters = filters or SearchFilters()

    distance = haversine_distance(
        user.lat,
        user.lng,
        restaurant.lat,
        restaurant.lng
    )

    dishes = db.scalars(
        select(Dish).where(
            Dish.restaurant_id == restaurant_id
        )
    ).all()

    results = [
        to_dish_result(dish, distance)
        for dish in dishes
        if matches_filters(
            user,
            restaurant,
            dish,
            filters,
            distance
        )
    ]

    return MenuResult(
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        is_open=restaurant.is_open,
        dishes=results
    )
