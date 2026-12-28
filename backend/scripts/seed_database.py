"""Import the supplied Twiggy JSON dataset into PostgreSQL."""
import json
from pathlib import Path
from sqlalchemy import select
from app.database import Base, engine, SessionLocal
from app.models.models import Restaurant, Dish

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_json(filename: str):
    with (DATA_DIR / filename).open(encoding="utf-8") as f:
        return json.load(f)



def seed():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        db.add_all([
            Restaurant(**row)
            for row in restaurants
        ])

        db.add_all([
            Dish(**row)
            for row in dishes
        ])

        db.commit()

        restaurant_count = db.scalar(
            select(__import__('sqlalchemy').func.count()).select_from(Restaurant)
        )
        dish_count = db.scalar(
            select(__import__('sqlalchemy').func.count()).select_from(Dish)
        )

        print(
            f"Seed complete: {restaurant_count} restaurants, "
            f"{dish_count} dishes"
        )


if __name__ == "__main__":
    seed()
