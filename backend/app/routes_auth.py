
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User

from backend.app.schemas import (
    SignupRequest,
    LoginRequest,
    ProfileInput,
    TokenResponse,
    UserResponse,
    CITY_CENTERS
)

from backend.app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)


router = APIRouter(prefix="/api", tags=["Authentication"])


def profile_values(profile: ProfileInput):
    approximate = profile.lat is None

    if approximate:
        lat, lng = CITY_CENTERS[profile.city]
    else:
        lat, lng = profile.lat, profile.lng

    return {
        "city": profile.city,
        "diet": profile.diet,
        "allergens": profile.allergens,
        "budget": profile.budget,
        "address": profile.address or (
            f"City centre, {profile.city}"
        ),
        "lat": lat,
        "lng": lng,
        "location_is_approximate": approximate
    }


@router.post(
    "/auth/signup",
    response_model=TokenResponse,
    status_code=201
)
def signup(
    request: SignupRequest,
    db: Session = Depends(get_db)
):
    email = str(request.email).lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = User(
        name=request.name,
        email=email,
        password_hash=hash_password(request.password),
        is_eval_user=False,
        **profile_values(request)
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    db.refresh(user)

    return {
        "token": create_access_token(user.id)
    }


@router.post(
    "/auth/login",
    response_model=TokenResponse
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == str(request.email).lower()
        )
    )

    if (
        user is None
        or user.password_hash is None
        or not verify_password(
            request.password,
            user.password_hash
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "token": create_access_token(user.id)
    }


@router.get(
    "/auth/me",
    response_model=UserResponse
)
def get_profile(
    user: User = Depends(get_current_user)
):
    return user


@router.put(
    "/auth/profile",
    response_model=UserResponse
)
def update_profile(
    request: ProfileInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    for key, value in profile_values(request).items():
        setattr(user, key, value)

    db.commit()
    db.refresh(user)

    return user


@router.post(
    "/eval/token",
    response_model=TokenResponse
)
def create_eval_token(
    request: ProfileInput,
    db: Session = Depends(get_db)
):
    user = User(
        name="Evaluation User",
        email=f"eval-{uuid4().hex}@example.invalid",
        password_hash=None,
        is_eval_user=True,
        **profile_values(request)
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "token": create_access_token(user.id)
    }
