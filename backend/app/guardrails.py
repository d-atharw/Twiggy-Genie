
from backend.app.models import User, Dish, Restaurant


def diet_allows(dish: Dish, diet: str) -> bool:
    if diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly

    if diet == "veg":
        return dish.veg_type == "veg"

    if diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}

    if diet == "nonveg":
        return dish.veg_type in {"veg", "egg", "nonveg"}

    return False


def conflicting_allergens(
    dish: Dish,
    allergens: list[str]
) -> set[str]:
    return set(dish.allergens).intersection(allergens)


def dish_violation(
    user: User,
    dish: Dish,
    restaurant: Restaurant
) -> str | None:

    if restaurant.city != user.city:
        return "Restaurant is outside your delivery city"

    if not restaurant.is_open:
        return "Restaurant is closed"

    if not diet_allows(dish, user.diet):
        return "Dish violates your dietary preference"

    conflicts = conflicting_allergens(
        dish,
        user.allergens
    )

    if conflicts:
        return (
            "Dish contains restricted allergens: "
            + ", ".join(sorted(conflicts))
        )

    return None
