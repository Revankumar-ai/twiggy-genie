
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Restaurant, Dish

router = APIRouter(prefix="/api", tags=["Menu"])


def dish_image_url(name: str) -> str:
    """Return a dish-specific food photo URL for menu cards."""
    value = name.lower()
    images = [
        (("paneer biryani", "paneer dum biryani"), "https://images.unsplash.com/photo-1631515243349-e0cb75fb8d3a?w=900&q=85"),
        (("chicken biryani", "hyderabadi chicken biryani"), "https://images.unsplash.com/photo-1563379091339-03246963d96c?w=900&q=85"),
        (("mutton biryani",), "https://images.unsplash.com/photo-1642821373181-696a54913e93?w=900&q=85"),
        (("veg biryani", "vegetable biryani"), "https://images.unsplash.com/photo-1599043513900-ed6fe01d3833?w=900&q=85"),
        (("biryani",), "https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=900&q=85"),
        (("dosa",), "https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=900&q=85"),
        (("idli",), "https://images.unsplash.com/photo-1589301760014-d929f3979ddd?w=900&q=85"),
        (("vada",), "https://images.unsplash.com/photo-1601050690597-df0568f70950?w=900&q=85"),
        (("upma",), "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=900&q=85"),
        (("pizza",), "https://images.unsplash.com/photo-1513104890138-7c749659a591?w=900&q=85"),
        (("burger",), "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=900&q=85"),
        (("cake", "dessert", "gulab jamun", "rasmalai"), "https://images.unsplash.com/photo-1551024506-0bccd828d307?w=900&q=85"),
        (("chicken",), "https://images.unsplash.com/photo-1604908176997-125f25cc6f3d?w=900&q=85"),
    ]
    for keywords, url in images:
        if any(keyword in value for keyword in keywords):
            return url
    return "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=900&q=85"


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id,
        Dish.is_available.is_(True)
    ).order_by(Dish.name).all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "is_open": restaurant.is_open
        },
        "count": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
                "image_url": dish.image_url
            }
            for dish in dishes
        ]
    }
