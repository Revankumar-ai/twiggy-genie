
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Restaurant

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("/search")
def search_restaurants(
    city: str = Query(..., description="City name"),
    cuisine: str | None = None,
    min_rating: float = 0,
    is_open: bool | None = True,
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant).filter(
        Restaurant.city.ilike(city)
    )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    if min_rating > 0:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    if is_open is not None:
        query = query.filter(
            Restaurant.is_open == is_open
        )

    restaurants = query.order_by(
        Restaurant.rating.desc()
    ).all()

    return {
        "count": len(restaurants),
        "restaurants": [
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band
            }
            for restaurant in restaurants
        ]
    }
