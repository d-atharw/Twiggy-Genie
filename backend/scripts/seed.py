
import json
import urllib.request
from pathlib import Path
from zipfile import ZipFile

from sqlalchemy import select, func

from backend.app.database import (
    Base,
    engine,
    SessionLocal,
)
from backend.app.models import Restaurant, Dish


DATASET_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/"
    "uploaded/1797832421911-twiggy_genie_v1.zip"
)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
ZIP_PATH = DATA_DIR / "twiggy_genie_v1.zip"


def download_dataset():
    DATA_DIR.mkdir(exist_ok=True)

    if not ZIP_PATH.exists():
        print("Downloading official dataset...")

        urllib.request.urlretrieve(
            DATASET_URL,
            ZIP_PATH
        )

    print("Dataset ready.")

def seed_database():
    bundled_data = ROOT / "evals" / "data"

    restaurants_path = bundled_data / "restaurants.json"
    dishes_path = bundled_data / "dishes.json"

    if restaurants_path.exists() and dishes_path.exists():
        print("Loading bundled dataset...")

        restaurants = json.loads(
            restaurants_path.read_text(encoding="utf-8-sig")
        )

        dishes = json.loads(
            dishes_path.read_text(encoding="utf-8-sig")
        )

    else:
        download_dataset()

        with ZipFile(ZIP_PATH) as archive:
            restaurants = json.loads(
                archive.read(
                    "twiggy_genie_v1/restaurants.json"
                )
            )

            dishes = json.loads(
                archive.read(
                    "twiggy_genie_v1/dishes.json"
                )
            )

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        restaurant_count = db.scalar(
            select(func.count()).select_from(Restaurant)
        )

        dish_count = db.scalar(
            select(func.count()).select_from(Dish)
        )

        if (
            restaurant_count == len(restaurants)
            and dish_count == len(dishes)
        ):
            print("Dataset already seeded. Skipping import.")
            return
        
    with SessionLocal.begin() as db:

        for restaurant in restaurants:
            db.merge(Restaurant(**restaurant))

        db.flush()

        for dish in dishes:
            db.merge(Dish(**dish))

    with SessionLocal() as db:
        restaurant_count = db.scalar(
            select(func.count()).select_from(Restaurant)
        )
        dish_count = db.scalar(
            select(func.count()).select_from(Dish)
        )

    print(f"Restaurants: {restaurant_count}")
    print(f"Dishes: {dish_count}")
    print("Database seeded successfully!")


if __name__ == "__main__":
    seed_database()
