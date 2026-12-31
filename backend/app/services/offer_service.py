
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.models import (
    User,
    Order,
    Restaurant,
    Offer,
    OfferRedemption,
    RestaurantOfferParticipation,
)


def find_best_order_offer(
    db: Session,
    user: User,
    subtotal: int,
    delivery_fee: int,
    restaurant_id: str,
    now: datetime | None = None,
    coupon_code: str | None = None,
):
    """
    Find the single best eligible offer for an order.

    Supports:
    - Automatic festival food offers
    - Automatic delivery offers
    - Customer-entered coupon offers

    Only one offer is selected per order.
    """

    if now is None:
        now = datetime.now(timezone.utc)

    normalized_code = (
        coupon_code.strip().upper()
        if coupon_code and coupon_code.strip()
        else None
    )

    has_previous_order = (
        db.query(Order.id)
        .filter(Order.user_id == user.id)
        .first()
        is not None
    )

    offers = (
        db.query(Offer)
        .filter(
            Offer.is_active.is_(True),
            Offer.start_at <= now,
            Offer.end_at >= now,
            Offer.offer_type == "DISCOUNT",
        )
        .all()
    )

    eligible_offers = []

    for offer in offers:

        target = (offer.target or "").upper()
        category = (offer.offer_category or "").upper()
        trigger = (offer.trigger_type or "").upper()

        # Determine whether this offer can be considered.
        is_automatic_festival = (
            trigger == "AUTOMATIC"
            and category == "FESTIVAL"
            and target == "FOOD"
        )

        is_automatic_delivery = (
            trigger == "AUTOMATIC"
            and target == "DELIVERY"
        )

        is_valid_coupon = (
            trigger == "COUPON"
            and category == "COUPON"
            and normalized_code is not None
            and (offer.code or "").strip().upper() == normalized_code
        )

        if not (
            is_automatic_festival
            or is_automatic_delivery
            or is_valid_coupon
        ):
            continue

        # Select the correct amount on which to calculate the discount.
        if target == "FOOD":
            discount_base = subtotal
        elif target == "DELIVERY":
            discount_base = delivery_fee
        else:
            continue

        if discount_base <= 0:
            continue

        if subtotal < (offer.min_order_value or 0):
            continue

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

        # Per-user usage limit.
        if offer.per_user_limit is not None:
            redemption_count = (
                db.query(OfferRedemption.id)
                .filter(
                    OfferRedemption.offer_id == offer.id,
                    OfferRedemption.user_id == user.id,
                    OfferRedemption.status.in_(
                        ["RESERVED", "REDEEMED"]
                    ),
                )
                .count()
            )

            if redemption_count >= offer.per_user_limit:
                continue

        # Restaurant-specific offer.
        if (
            offer.restaurant_id
            and offer.restaurant_id != restaurant_id
        ):
            continue

        if offer.restaurant_id:
            restaurant = (
                db.query(Restaurant)
                .filter(Restaurant.id == offer.restaurant_id)
                .first()
            )

            if not restaurant:
                continue

            if (
                restaurant.city
                and user.city
                and restaurant.city.strip().lower()
                != user.city.strip().lower()
            ):
                continue

        # Check restaurant participation.
        if (
            offer.restaurant_participation_required
            and (offer.restaurant_funding_percent or 0) > 0
        ):
            participation = (
                db.query(RestaurantOfferParticipation)
                .filter(
                    RestaurantOfferParticipation.offer_id == offer.id,
                    RestaurantOfferParticipation.restaurant_id
                    == restaurant_id,
                    RestaurantOfferParticipation.status == "ACCEPTED",
                )
                .first()
            )

            if not participation:
                continue

        # Calculate discount.
        if offer.discount_type == "FIXED":
            calculated_discount = int(round(offer.discount_value))

        elif offer.discount_type == "PERCENTAGE":
            calculated_discount = int(
                round(
                    discount_base
                    * offer.discount_value
                    / 100
                )
            )

        else:
            continue

        if offer.max_discount is not None:
            calculated_discount = min(
                calculated_discount,
                int(round(offer.max_discount)),
            )

        # Never discount more than the applicable amount.
        discount = min(calculated_discount, discount_base)

        if discount <= 0:
            continue

        # Validate funding percentages.
        platform_percent = float(
            offer.platform_funding_percent or 0
        )
        restaurant_percent = float(
            offer.restaurant_funding_percent or 0
        )

        if (
            platform_percent < 0
            or restaurant_percent < 0
            or abs(
                platform_percent + restaurant_percent - 100
            ) > 0.01
        ):
            continue

        platform_contribution = int(
            round(discount * platform_percent / 100)
        )

        restaurant_contribution = (
            discount - platform_contribution
        )

        # Check available platform budget.
        if offer.platform_budget is not None:
            available_budget = (
                float(offer.platform_budget or 0)
                - float(offer.platform_spent or 0)
                - float(offer.platform_reserved or 0)
            )

            if platform_contribution > available_budget:
                continue

        eligible_offers.append(
            {
                "offer": offer,
                "discount": discount,
                "platform_contribution": platform_contribution,
                "restaurant_contribution": restaurant_contribution,
            }
        )

    if not eligible_offers:
        return None

    # Select the offer giving the highest customer discount.
    return max(
        eligible_offers,
        key=lambda item: item["discount"],
    )
