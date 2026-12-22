
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User
from backend.app.auth import get_current_user

from backend.app.commerce import (
    search_restaurants,
    get_filtered_menu
)

from backend.app.commerce_schemas import (
    SearchFilters,
    SearchResult,
    MenuResult
)


router = APIRouter(
    prefix="/api/commerce",
    tags=["Commerce"]
)


@router.post(
    "/search",
    response_model=SearchResult
)
def search(
    filters: SearchFilters,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return search_restaurants(db, user, filters)


@router.get(
    "/restaurants/{restaurant_id}/menu",
    response_model=MenuResult
)
def menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    try:
        return get_filtered_menu(
            db, user, restaurant_id
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )
