from uuid import uuid4

from sqlalchemy import (
    String, Integer, Float, Boolean, Text, JSON,
    ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(
        String(10), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(150))
    city: Mapped[str] = mapped_column(
        String(50), index=True
    )
    cuisine: Mapped[str] = mapped_column(
        String(100), index=True
    )
    description: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    open_hours: Mapped[str] = mapped_column(String(50))
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(
        String(10), primary_key=True
    )
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id"),
        index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    veg_type: Mapped[str] = mapped_column(
        String(20), index=True
    )
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list[str]] = mapped_column(JSON)
    price: Mapped[int] = mapped_column(Integer)
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )

    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    name: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(50))
    address: Mapped[str] = mapped_column(Text)

    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)

    location_is_approximate: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    diet: Mapped[str] = mapped_column(String(20))

    allergens: Mapped[list[str]] = mapped_column(
        JSON,
        default=list
    )

    budget: Mapped[int] = mapped_column(
        Integer,
        default=500
    )

    is_eval_user: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )


class Cart(Base):
    __tablename__ = "carts"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True
    )

    version: Mapped[int] = mapped_column(
        Integer, default=0
    )

    spending_limit: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("carts.user_id"),
        primary_key=True
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id"),
        primary_key=True
    )

    quantity: Mapped[int] = mapped_column(Integer)


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True
    )

    fingerprint: Mapped[str] = mapped_column(String(64))

    expires_at: Mapped[int] = mapped_column(Integer)

    stage: Mapped[int] = mapped_column(
        Integer, default=1
    )

    consumed: Mapped[bool] = mapped_column(
        Boolean, default=False
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True
    )

    items: Mapped[list] = mapped_column(JSON)

    total: Mapped[int] = mapped_column(Integer)

    address: Mapped[str] = mapped_column(Text)

    placed_at: Mapped[int] = mapped_column(Integer)

    cancelled_at: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )


class ChatState(Base):
    __tablename__ = "chat_states"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True
    )

    history: Mapped[list] = mapped_column(
        JSON, default=list
    )

    pending_preview: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
