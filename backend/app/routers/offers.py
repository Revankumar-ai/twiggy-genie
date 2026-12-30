
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from app.models.models import (
    User,
    Offer,
    Order,
    Restaurant,
    RestaurantOfferParticipation,
)

router = APIRouter(
    prefix="/api/offers",
    tags=["Customer Offers"],
)


@router.get("/available")
def get_available_offers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    # Check whether this customer has placed any orders.
    has_previous_order = (
        db.query(Order.id)
        .filter(Order.user_id == current_user.id)
        .first()
        is not None
    )

    offers = (
        db.query(Offer)
        .filter(
            Offer.is_active.is_(True),
            Offer.start_at <= now,
            Offer.end_at >= now,
        )
        .order_by(Offer.created_at.desc())
        .all()
    )

    available = []

    for offer in offers:

        # Exclude offers whose usage limit has been reached.
        if (
            offer.usage_limit is not None
            and offer.usage_count >= offer.usage_limit
        ):
            continue

        # Customer eligibility.
        eligibility = (
            offer.eligibility_type or "ALL_CUSTOMERS"
        ).upper()

        if eligibility == "NEW_CUSTOMERS" and has_previous_order:
            continue

        if eligibility == "EXISTING_CUSTOMERS" and not has_previous_order:
            continue

        # Exclude BOGO offers from coupon application for now.
        # We will implement BOGO separately with item-level validation.
        if (offer.offer_type or "DISCOUNT").upper() == "BOGO":
            continue

        restaurant_name = None

        # Check restaurant-specific offers.
        if offer.restaurant_id:
            restaurant = db.query(Restaurant).filter(
                Restaurant.id == offer.restaurant_id
            ).first()

            if not restaurant:
                continue

            if (
                restaurant.city.strip().lower()
                != current_user.city.strip().lower()
            ):
                continue

            restaurant_name = restaurant.name

            # Restaurant-funded offers requiring participation
            # must be accepted by that restaurant.
            if (
                offer.restaurant_participation_required
                and (offer.restaurant_funding_percent or 0) > 0
            ):
                participation = db.query(
                    RestaurantOfferParticipation
                ).filter(
                    RestaurantOfferParticipation.offer_id == offer.id,
                    RestaurantOfferParticipation.restaurant_id == restaurant.id,
                    RestaurantOfferParticipation.status == "ACCEPTED",
                ).first()

                if not participation:
                    continue

        available.append({
            "id": offer.id,
            "title": offer.title,
            "description": offer.description,
            "offer_category": offer.offer_category,
            "target": offer.target,
            "trigger_type": offer.trigger_type,
            "code": offer.code,
            "discount_type": offer.discount_type,
            "discount_value": offer.discount_value,
            "max_discount": offer.max_discount,
            "min_order_value": offer.min_order_value,
            "start_at": offer.start_at.isoformat() if offer.start_at else None,
            "end_at": offer.end_at.isoformat() if offer.end_at else None,
            "restaurant_id": offer.restaurant_id,
            "restaurant_name": restaurant_name,
            "eligibility_type": eligibility,
        })

    return {
        "total_offers": len(available),
        "offers": available,
    }
