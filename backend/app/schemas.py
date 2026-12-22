
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator
)


CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "milk": "dairy",
    "eggs": "egg",
    "tree_nuts": "tree_nut",
    "wheat": "gluten",
    "prawns": "shellfish",
    "shrimp": "shellfish",
}


ALLOWED_ALLERGENS = {
    "peanut", "tree_nut", "dairy",
    "gluten", "soy", "egg", "shellfish"
}


class ProfileInput(BaseModel):
    city: str

    diet: Literal[
        "veg", "jain", "eggetarian", "nonveg"
    ]

    allergens: list[str] = Field(default_factory=list)

    budget: int = Field(
        default=500,
        gt=0,
        le=100000
    )

    address: str | None = Field(
        default=None,
        max_length=500
    )

    lat: float | None = Field(
        default=None, ge=-90, le=90
    )

    lng: float | None = Field(
        default=None, ge=-180, le=180
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):
        value = value.strip().title()

        if value == "Bangalore":
            value = "Bengaluru"

        if value not in CITY_CENTERS:
            raise ValueError("Unsupported delivery city")

        return value

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):
        result = set()

        for value in values:
            value = (
                value.strip()
                .lower()
                .replace(" ", "_")
                .replace("-", "_")
            )

            if value == "nuts":
                result.update({"peanut", "tree_nut"})
                continue

            value = ALLERGEN_ALIASES.get(value, value)

            if value not in ALLOWED_ALLERGENS:
                raise ValueError(
                    f"Unsupported allergen: {value}"
                )

            result.add(value)

        return sorted(result)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError(
                "Provide both latitude and longitude"
            )

        return self


class SignupRequest(ProfileInput):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    address: str = Field(min_length=5, max_length=500)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    token: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    city: str
    address: str
    lat: float
    lng: float
    location_is_approximate: bool
    diet: str
    allergens: list[str]
    budget: int
