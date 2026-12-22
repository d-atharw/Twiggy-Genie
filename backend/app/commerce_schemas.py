
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator
)

from backend.app.schemas import ProfileInput


class SearchFilters(BaseModel):
    query: str | None = Field(default=None, max_length=150)
    cuisine: str | None = Field(default=None, max_length=100)

    diet: Literal[
        "veg", "jain", "eggetarian", "nonveg"
    ] | None = None

    max_price: int | None = Field(default=None, gt=0)

    min_rating: float | None = Field(
        default=None, ge=0, le=5
    )

    min_dish_rating: float | None = Field(
        default=None, ge=0, le=5
    )

    max_eta_minutes: int | None = Field(
        default=None, gt=0
    )

    min_spice: int | None = Field(
        default=None, ge=1, le=5
    )

    max_spice: int | None = Field(
        default=None, ge=1, le=5
    )

    exclude_allergens: list[str] = Field(
        default_factory=list
    )

    limit: int = Field(default=10, ge=1, le=30)

    @field_validator("exclude_allergens")
    @classmethod
    def validate_allergens(cls, values):
        return ProfileInput.normalize_allergens(values)

    @model_validator(mode="after")
    def validate_spice_range(self):
        if (
            self.min_spice is not None
            and self.max_spice is not None
            and self.min_spice > self.max_spice
        ):
            raise ValueError("Invalid spice range")

        return self


class DishResult(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int


class RestaurantResult(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    distance_km: float
    min_price: int
    min_eta_minutes: int
    matching_dish_count: int
    dishes: list[DishResult]


class SearchResult(BaseModel):
    effective_price_limit: int
    count: int
    restaurants: list[RestaurantResult]


class MenuResult(BaseModel):
    restaurant_id: str
    restaurant_name: str
    is_open: bool
    dishes: list[DishResult]
