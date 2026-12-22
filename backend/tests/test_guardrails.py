
from types import SimpleNamespace

from backend.app.guardrails import (
    diet_allows,
    dish_violation,
    conflicting_allergens
)

from backend.app.commerce import (
    haversine_distance,
    delivery_eta_minutes
)


def make_dish(
    veg_type="veg",
    jain_friendly=True,
    allergens=None
):
    return SimpleNamespace(
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        allergens=allergens or []
    )


def test_vegetarian_rejects_chicken():
    dish = make_dish("nonveg")
    assert not diet_allows(dish, "veg")


def test_jain_rejects_non_jain_dish():
    dish = make_dish(
        veg_type="veg",
        jain_friendly=False
    )

    assert not diet_allows(dish, "jain")


def test_eggetarian_allows_egg():
    dish = make_dish("egg")
    assert diet_allows(dish, "eggetarian")


def test_eggetarian_rejects_meat():
    dish = make_dish("nonveg")
    assert not diet_allows(dish, "eggetarian")


def test_allergen_detection():
    dish = make_dish(allergens=["peanut", "dairy"])

    assert conflicting_allergens(
        dish, ["peanut"]
    ) == {"peanut"}


def test_closed_restaurant():
    user = SimpleNamespace(
        diet="veg",
        allergens=[],
        city="Bengaluru"
    )

    restaurant = SimpleNamespace(
        city="Bengaluru",
        is_open=False
    )

    assert dish_violation(
        user, make_dish(), restaurant
    ) == "Restaurant is closed"


def test_allergen_guardrail():
    user = SimpleNamespace(
        diet="veg",
        allergens=["peanut"],
        city="Bengaluru"
    )

    restaurant = SimpleNamespace(
        city="Bengaluru",
        is_open=True
    )

    dish = make_dish(allergens=["peanut"])

    assert dish_violation(
        user, dish, restaurant
    ) is not None


def test_same_location_distance():
    distance = haversine_distance(
        12.9716, 77.5946,
        12.9716, 77.5946
    )

    assert distance == 0


def test_delivery_eta():
    assert delivery_eta_minutes(15, 4) == 27
