from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.routes_chat import router as chat_router
from backend.app.mcp_server import mcp, mcp_app
from backend.app.database import get_db
from backend.app.models import Restaurant, Dish
from backend.app.routes_auth import router as auth_router
from backend.app.routes_commerce import router as commerce_router
from backend.app.routes_orders import router as orders_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield
app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering over MCP",
    version="0.1.0",
    lifespan=lifespan
)

app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(orders_router)
app.include_router(chat_router)

FRONTEND_DIST = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "dist"
)


@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"

    if index_file.exists():
        return FileResponse(index_file)

    return {"message": "Welcome to Twiggy Genie!"}

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }


@app.get("/api/restaurants")
def list_restaurants(
    city: str | None = None,
    db: Session = Depends(get_db)
):
    query = select(Restaurant)

    if city:
        query = query.where(
            func.lower(Restaurant.city) == city.lower()
        )

    restaurants = db.scalars(query).all()

    return [
        {
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "rating": r.rating,
            "is_open": r.is_open
        }
        for r in restaurants
    ]


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.get(Restaurant, restaurant_id)

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    dishes = db.scalars(
        select(Dish).where(
            Dish.restaurant_id == restaurant_id
        )
    ).all()

    return [
        {
            "id": d.id,
            "name": d.name,
            "veg_type": d.veg_type,
            "jain_friendly": d.jain_friendly,
            "spice_level": d.spice_level,
            "allergens": d.allergens,
            "price": d.price,
            "prep_minutes": d.prep_minutes,
            "rating": d.rating
        }
        for d in dishes
    ]
    
if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="frontend-assets"
    )

app.mount("/", mcp_app)