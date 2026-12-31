
import hashlib
import json
import math
import logging

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from app.services.offer_service import find_best_order_offer
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.auth import get_current_user
from app.config import settings

from app.models.models import (
    User,
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation,
    Payment,
    DeliveryPartner,
    Offer,
    OfferRedemption,
    RestaurantOfferParticipation,
)

from app.services.payment_service import (
    create_razorpay_order,
    create_razorpay_refund,
    rupees_to_paise,
    PaymentGatewayError,
)


router = APIRouter(prefix="/api/cart", tags=["Cart"])


def calculate_delivery_fee(
    restaurant: Restaurant,
    delivery_address: dict | None,
) -> tuple[float, int]:

    if not delivery_address:
        raise HTTPException(
            status_code=400,
            detail="Please save your delivery address with map coordinates."
        )

    try:
        customer_lat = float(delivery_address["latitude"])
        customer_lng = float(delivery_address["longitude"])
        restaurant_lat = float(restaurant.lat)
        restaurant_lng = float(restaurant.lng)

    except (KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Valid restaurant and customer map coordinates are required."
        )

    if not all(math.isfinite(v) for v in (
        customer_lat, customer_lng, restaurant_lat, restaurant_lng
    )):
        raise HTTPException(
            status_code=400,
            detail="Invalid map coordinates."
        )

    if not (-90 <= customer_lat <= 90 and -180 <= customer_lng <= 180):
        raise HTTPException(
            status_code=400,
            detail="Customer coordinates are out of range."
        )

    if not (-90 <= restaurant_lat <= 90 and -180 <= restaurant_lng <= 180):
        raise HTTPException(
            status_code=400,
            detail="Restaurant coordinates are out of range."
        )

    # Haversine distance in kilometres
    earth_radius_km = 6371.0

    lat1 = math.radians(restaurant_lat)
    lat2 = math.radians(customer_lat)
    delta_lat = math.radians(customer_lat - restaurant_lat)
    delta_lng = math.radians(customer_lng - restaurant_lng)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    distance_km = 2 * earth_radius_km * math.asin(
        math.sqrt(min(1.0, a))
    )

    # Maximum delivery distance: 30 km
    if distance_km > 30:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is outside our 30 km delivery range."
        )

    # Use the same rounded distance for customer and partner calculations
    distance_km = round(distance_km, 2)

    # Customer delivery charge: ₹20 base + ₹8 per km
    delivery_fee = math.ceil(20 + (distance_km * 8))

    return distance_km, delivery_fee


def calculate_peak_fee():
    """₹10 during lunch and dinner peak hours in India."""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))

    current_time = now.hour * 60 + now.minute

    lunch_peak = 12 * 60 <= current_time < 15 * 60
    dinner_peak = 19 * 60 <= current_time < 22 * 60

    return 10 if lunch_peak or dinner_peak else 0


def calculate_surge_fee(db: Session):
    """
    Calculate surge fee based on ready orders
    and available delivery partners.
    Maximum surge fee: ₹30.
    """

    ready_orders = (
        db.query(Order)
        .filter(Order.status == "READY_FOR_PICKUP")
        .count()
    )

    available_partners = (
        db.query(DeliveryPartner)
        .filter(
            DeliveryPartner.is_active == True,
            DeliveryPartner.is_available == True,
        )
        .count()
    )

    if available_partners <= 0:
        return 0

    demand_ratio = ready_orders / available_partners

    if demand_ratio <= 1:
        return 0

    surge_rupees = min(30, (demand_ratio - 1) * 10)

    return math.ceil(surge_rupees)


def find_automatic_delivery_offer(
    db: Session,
    user: User,
    subtotal: int,
    delivery_fee: int,
    restaurant_id: str,
    now: datetime,
):
    """
    Find the best eligible automatic delivery offer.
    Returns None when no offer is eligible.
    """

    if delivery_fee <= 0:
        return None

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
            Offer.trigger_type == "AUTOMATIC",
            Offer.target == "DELIVERY",
            Offer.offer_type == "DISCOUNT",
            Offer.start_at <= now,
            Offer.end_at >= now,
        )
        .order_by(Offer.created_at.desc())
        .all()
    )

    eligible_offers = []

    for offer in offers:

        # Minimum order value is checked against food subtotal.
        if subtotal < offer.min_order_value:
            continue

        if (
            offer.usage_limit is not None
            and offer.usage_count >= offer.usage_limit
        ):
            continue

        eligibility = (offer.eligibility_type or "ALL_CUSTOMERS").upper()

        if eligibility == "NEW_CUSTOMERS" and has_previous_order:
            continue

        if eligibility == "EXISTING_CUSTOMERS" and not has_previous_order:
            continue

        # Check per-customer redemption limit.
        if offer.per_user_limit is not None:
            user_redemptions = (
                db.query(OfferRedemption.id)
                .filter(
                    OfferRedemption.offer_id == offer.id,
                    OfferRedemption.user_id == user.id,
                    OfferRedemption.status.in_(["RESERVED", "REDEEMED"]),
                )
                .count()
            )

            if user_redemptions >= offer.per_user_limit:
                continue

        # Check restaurant-specific offer.
        if offer.restaurant_id and offer.restaurant_id != restaurant_id:
            continue

        if offer.restaurant_id:
            restaurant = (
                db.query(Restaurant)
                .filter(Restaurant.id == offer.restaurant_id)
                .first()
            )

            if not restaurant:
                continue

            if restaurant.city.strip().lower() != user.city.strip().lower():
                continue

        if (
            offer.restaurant_participation_required
            and (offer.restaurant_funding_percent or 0) > 0
        ):
            participation = (
                db.query(RestaurantOfferParticipation)
                .filter(
                    RestaurantOfferParticipation.offer_id == offer.id,
                    RestaurantOfferParticipation.restaurant_id == restaurant_id,
                    RestaurantOfferParticipation.status == "ACCEPTED",
                )
                .first()
            )

            if not participation:
                continue

        if offer.discount_type == "FIXED":
            calculated_discount = int(round(offer.discount_value))

        elif offer.discount_type == "PERCENTAGE":
            calculated_discount = int(
                round(delivery_fee * offer.discount_value / 100)
            )

        else:
            continue

        if offer.max_discount is not None:
            calculated_discount = min(
                calculated_discount,
                int(round(offer.max_discount)),
            )

        # A delivery offer cannot discount more than the delivery fee.
        discount = min(calculated_discount, delivery_fee)

        if discount <= 0:
            continue

        platform_percent = float(offer.platform_funding_percent or 0)
        restaurant_percent = float(offer.restaurant_funding_percent or 0)

        if (
            platform_percent < 0
            or restaurant_percent < 0
            or abs(platform_percent + restaurant_percent - 100) > 0.01
        ):
            continue

        platform_contribution = int(
            round(discount * platform_percent / 100)
        )
        restaurant_contribution = discount - platform_contribution

        # Check available platform budget.
        if offer.platform_budget is not None:
            available_budget = (
                offer.platform_budget
                - offer.platform_spent
                - offer.platform_reserved
            )

            if platform_contribution > available_budget:
                continue

        eligible_offers.append({
            "offer": offer,
            "discount": discount,
            "platform_contribution": platform_contribution,
            "restaurant_contribution": restaurant_contribution,
        })

    if not eligible_offers:
        return None

    # Apply the offer giving the highest customer discount.
    return max(
        eligible_offers,
        key=lambda item: item["discount"],
    )

# ==========================================
# REQUEST MODELS
# ==========================================

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)

class UpdateCartQuantityRequest(BaseModel):
    quantity: int = Field(ge=1, le=50)
    
class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    payment_method: str = Field(
        default="RAZORPAY",
        pattern="^(RAZORPAY|COD)$",
    )


# ==========================================
# DIETARY AND ALLERGEN VALIDATION
# ==========================================

def check_dietary_rules(user: User, dish: Dish):

    diet = (user.diet or "").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet in ["veg", "vegetarian", "jain"]:
        if veg_type not in ["veg", "vegetarian"]:
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your vegetarian diet.",
            )

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=400,
            detail="This dish is not Jain-friendly.",
        )

    
    user_allergens = user.allergens or []
    dish_allergens = dish.allergens or []

    normalized_user_allergens = {
        str(a).strip().lower() for a in user_allergens
    }

    normalized_dish_allergens = {
        str(a).strip().lower() for a in dish_allergens
    }

    # Unknown allergen information must not be treated as safe.
    if normalized_user_allergens and not normalized_dish_allergens:
        raise HTTPException(
            status_code=400,
            detail="Allergen information is unavailable for this dish. "
                   "Please choose another dish with allergen information."
        )

    matched_allergens = (
        normalized_user_allergens & normalized_dish_allergens
    )

    if matched_allergens:
        raise HTTPException(
            status_code=400,
            detail="Dish contains your allergen(s): "
                  + ", ".join(sorted(matched_allergens))
        )


# ==========================================
# CART FINGERPRINT
# ==========================================

def create_cart_fingerprint(cart: Cart):

    cart_data = []

    for item in sorted(cart.items, key=lambda x: x.dish_id):

        if not item.dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in your cart is no longer available.",
            )

        cart_data.append({
            "dish_id": item.dish_id,
            "quantity": item.quantity,
            "price": int(item.dish.price),
        })

    raw_data = json.dumps(cart_data, sort_keys=True)

    return hashlib.sha256(
        raw_data.encode("utf-8")
    ).hexdigest()


# ==========================================
# ADD DISH TO CART
# ==========================================

@router.post("/add")
def add_to_cart(
    request: AddToCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    dish = (
        db.query(Dish)
        .options(joinedload(Dish.restaurant))
        .filter(Dish.id == request.dish_id)
        .first()
    )

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Dish not found.",
        )
    if not dish.is_available:
        raise HTTPException(
            status_code=409,
            detail="This dish is currently unavailable. Please choose another dish."
        )

    restaurant = dish.restaurant

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed.",
        )

    if restaurant.city.lower() != user.city.lower():
        raise HTTPException(
            status_code=400,
            detail="Restaurant is not available in your city.",
        )

    check_dietary_rules(user, dish)

    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        cart = Cart(
            user_id=user.id,
            status="active",
        )
        db.add(cart)
        db.flush()

    db.refresh(cart)
    _ = cart.items

    existing_restaurant_ids = {
        item.dish.restaurant_id
        for item in cart.items
        if item.dish is not None
    }

    if existing_restaurant_ids and restaurant.id not in existing_restaurant_ids:
        raise HTTPException(
            status_code=400,
            detail=(
                "Your cart already contains items from another restaurant. "
                "Clear it before adding dishes from a different restaurant."
            ),
        )

    cart_item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id,
        )
        .first()
    )

    if cart_item:
        if cart_item.quantity + request.quantity > 50:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity for a dish is 50.",
            )

        cart_item.quantity += request.quantity

    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity,
        )
        db.add(cart_item)

    try:
        db.commit()
        db.refresh(cart_item)

    except Exception:
        db.rollback()
        logging.exception("Add to cart failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to add dish to cart.",
        )

    return {
        "message": "Dish added to cart successfully.",
        "dish": dish.name,
        "quantity": cart_item.quantity,
        "cart_id": cart.id,
    }


# ==========================================
# VIEW CART
# ==========================================

@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish)
        )
        .filter(
            Cart.user_id == current_user.id,
            Cart.status == "active",
        )
        .first()
    )

    if not cart or not cart.items:
        return {
            "message": "Your cart is empty.",
            "cart_id": cart.id if cart else None,
            "restaurant_id": None,
            "items": [],
            "item_count": 0,
            "subtotal": 0,
            "delivery_fee": 0,
            "total": 0,
        }

    items = []
    subtotal = 0
    item_count = 0
    restaurant_id = None

    for item in cart.items:
        dish = item.dish

        if not dish:
            continue

        unit_price = int(dish.price)
        line_total = unit_price * item.quantity

        subtotal += line_total
        item_count += item.quantity

        if restaurant_id is None:
            restaurant_id = dish.restaurant_id

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": unit_price,
            "line_total": line_total,
            "is_available": dish.is_available,
        })

    return {
        "message": "Cart retrieved successfully.",
        "cart_id": cart.id,
        "restaurant_id": restaurant_id,
        "items": items,
        "item_count": item_count,
        "subtotal": subtotal,
        "delivery_fee": 0,
        "total": subtotal,
    }


# ==========================================
# UPDATE CART ITEM QUANTITY
# ==========================================

@router.patch("/items/{dish_id}")
def update_cart_quantity(
    dish_id: str,
    request: UpdateCartQuantityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == current_user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        raise HTTPException(status_code=404, detail="Active cart not found.")

    item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
        .with_for_update()
        .first()
    )

    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found.")

    item.quantity = request.quantity

    try:
        db.commit()
    except Exception:
        db.rollback()
        logging.exception("Cart quantity update failed")
        raise HTTPException(status_code=500, detail="Unable to update quantity.")

    return {"message": "Quantity updated.", "quantity": request.quantity}


# ==========================================
# REMOVE ONE CART ITEM
# ==========================================

@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == current_user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        raise HTTPException(status_code=404, detail="Active cart not found.")

    item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
        .first()
    )

    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found.")

    try:
        db.delete(item)
        db.commit()
    except Exception:
        db.rollback()
        logging.exception("Cart item removal failed")
        raise HTTPException(status_code=500, detail="Unable to remove item.")

    return {"message": "Item removed successfully."}


# ==========================================
# REMOVE ALL CART ITEMS
# ==========================================

@router.delete("/clear")
def clear_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == current_user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        return {"message": "Cart is already empty."}

    try:
        db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).delete(synchronize_session=False)

        db.commit()
    except Exception:
        db.rollback()
        logging.exception("Clear cart failed")
        raise HTTPException(status_code=500, detail="Unable to clear cart.")

    return {"message": "All cart items removed."}


# ==========================================
# PREVIEW ORDER
# ==========================================

@router.post("/preview")
def preview_order(
    coupon_code: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    db.refresh(cart)
    _ = cart.items

    if not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    items = []
    subtotal = 0
    restaurant_ids = set()

    for item in cart.items:

        dish = item.dish

        if not dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in your cart is no longer available.",
            )
        if not dish.is_available:
            raise HTTPException(
                status_code=409,
                detail=f"{dish.name} is currently unavailable. Please remove it from your cart."
            )

        restaurant_ids.add(dish.restaurant_id)

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == dish.restaurant_id)
            .first()
        )

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="Restaurant is currently closed.",
            )

        if restaurant.city.lower() != user.city.lower():
            raise HTTPException(
                status_code=400,
                detail="Restaurant is not available in your city.",
            )

        check_dietary_rules(user, dish)

        unit_price = int(dish.price)
        line_total = unit_price * item.quantity

        subtotal += line_total

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": unit_price,
            "line_total": line_total,
        })

    if len(restaurant_ids) != 1:
        raise HTTPException(
            status_code=400,
            detail="Your cart must contain dishes from exactly one restaurant.",
        )
    restaurant_id = next(iter(restaurant_ids))

    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.id == restaurant_id)
        .first()
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )
    if not user.address:
        raise HTTPException(
            status_code=400,
            detail="Please add a delivery address before ordering.",
        )

    delivery_distance_km, delivery_fee = calculate_delivery_fee(
        restaurant,
        user.address,
    )

    peak_fee = calculate_peak_fee()
    surge_fee = calculate_surge_fee(db)

    now = datetime.now(timezone.utc)

    selected_offer = find_best_order_offer(
        db=db,
        user=user,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        restaurant_id=restaurant_id,
        now=now,
        coupon_code=coupon_code,
    )

    offer_id = None
    offer_code = None
    offer_target = None
    offer_discount = 0
    platform_discount = 0
    restaurant_discount = 0
    offer_title = None

    if selected_offer:
        offer = selected_offer["offer"]

        offer_id = offer.id
        offer_code = offer.code
        offer_target = offer.target
        offer_discount = selected_offer["discount"]
        platform_discount = selected_offer["platform_contribution"]
        restaurant_discount = selected_offer["restaurant_contribution"]
        offer_title = offer.title

    total = (
        subtotal
        + delivery_fee
        + peak_fee
        + surge_fee
        - offer_discount
    )

    if total > user.default_budget:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Your total bill is ₹{total}, "
                f"which exceeds your budget of ₹{user.default_budget}."
            ),
        )

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        cart_fingerprint=create_cart_fingerprint(cart),
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        peak_fee=peak_fee,
        surge_fee=surge_fee,
        delivery_distance_km=delivery_distance_km,
        offer_id=offer_id,
        offer_code=offer_code,
        offer_target=offer_target,
        offer_discount=offer_discount,
        platform_discount=platform_discount,
        restaurant_discount=restaurant_discount,
        total=total,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    try:
        db.add(confirmation)
        db.commit()
        db.refresh(confirmation)

    except Exception:
        db.rollback()
        logging.exception("Order preview failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to create order preview.",
        )

    return {
        "message": "Order preview created. Please confirm before ordering.",
        "confirmation_id": confirmation.id,
        "expires_at": confirmation.expires_at.isoformat(),
        "cart_id": cart.id,
        "items": items,
        "subtotal": subtotal,
        "delivery_distance_km": delivery_distance_km,
        "delivery_fee": delivery_fee,
        "peak_fee": peak_fee,
        "surge_fee": surge_fee,
        "offer_id": offer_id,
        "offer_title": offer_title,
        "offer_code": offer_code,
        "offer_target": offer_target,
        "offer_discount": offer_discount,
        "platform_discount": platform_discount,
        "restaurant_discount": restaurant_discount,
        "total": total,
        "requires_confirmation": True,
    }


# ==========================================
# PLACE ORDER WITH PAYMENT
# ==========================================

@router.post("/place-order")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .with_for_update()
        .first()
    )

    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    db.refresh(cart)
    _ = cart.items

    if not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    confirmation = (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.id == request.confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.cart_id == cart.id,
        )
        .with_for_update()
        .first()
    )

    if not confirmation:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID.",
        )

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="This confirmation ID has already been used.",
        )

    now = datetime.now(timezone.utc)
    expires_at = confirmation.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="Confirmation expired. Please preview your order again.",
        )

    if create_cart_fingerprint(cart) != confirmation.cart_fingerprint:
        raise HTTPException(
            status_code=400,
            detail="Your cart has changed. Please preview your order again.",
        )

    subtotal = 0
    order_items = []
    restaurant_ids = set()

    for item in cart.items:

        dish = item.dish

        if not dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in your cart is no longer available.",
            )
        if not dish.is_available:
            raise HTTPException(
                status_code=409,
                detail=f"{dish.name} is currently unavailable. Please remove it from your cart."
            )

        restaurant_ids.add(dish.restaurant_id)

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == dish.restaurant_id)
            .first()
        )

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="Restaurant is currently closed.",
            )

        if restaurant.city.lower() != user.city.lower():
            raise HTTPException(
                status_code=400,
                detail="Restaurant is not available in your city.",
            )

        check_dietary_rules(user, dish)

        unit_price = int(dish.price)
        subtotal += unit_price * item.quantity

        order_items.append(
            OrderItem(
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=unit_price,
                quantity=item.quantity,
            )
        )

    if len(restaurant_ids) != 1:
        raise HTTPException(
            status_code=400,
            detail="Your cart must contain dishes from exactly one restaurant.",
        )

    if not user.address:
        raise HTTPException(
            status_code=400,
            detail="Please add a delivery address before ordering.",
        )

    restaurant_id = next(iter(restaurant_ids))

    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.id == restaurant_id)
        .first()
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    # Use the exact charges saved during order preview
    delivery_distance_km = confirmation.delivery_distance_km
    delivery_fee = confirmation.delivery_fee
    peak_fee = confirmation.peak_fee
    surge_fee = confirmation.surge_fee
    total = confirmation.total
    offer_id = confirmation.offer_id
    offer_code = confirmation.offer_code
    offer_target = confirmation.offer_target
    offer_discount = int(confirmation.offer_discount or 0)
    platform_discount = int(confirmation.platform_discount or 0)
    restaurant_discount = int(confirmation.restaurant_discount or 0)

    # Validate that the cart has not changed
    if subtotal != confirmation.subtotal:
        raise HTTPException(
            status_code=400,
            detail="Cart subtotal changed. Please preview your order again.",
        )

    # Validate the delivery address and distance
    current_distance_km, current_delivery_fee = calculate_delivery_fee(
        restaurant,
        user.address,
    )

    if (
        current_distance_km != confirmation.delivery_distance_km
        or current_delivery_fee != confirmation.delivery_fee
    ):
        raise HTTPException(
            status_code=400,
            detail="Delivery details changed. Please preview your order again.",
        )

    if total > user.default_budget:
        raise HTTPException(
            status_code=400,
            detail="Your confirmed order total exceeds your budget.",
        )


    # Restaurant commission: 10% of food subtotal
    commission_rate = 10.0
    commission_amount = int(round(subtotal * commission_rate / 100))

    # Restaurant earnings exclude delivery fee
    restaurant_earning = subtotal - commission_amount

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        peak_fee=peak_fee,
        surge_fee=surge_fee,
        delivery_distance_km=delivery_distance_km,
        total=total,
        commission_rate=commission_rate,
        commission_amount=commission_amount,
        restaurant_earning=restaurant_earning,
        delivery_address=user.address,
        items=order_items,
        offer_id=offer_id,
        offer_code=offer_code,
        offer_target=offer_target,
        offer_discount=offer_discount,
        platform_discount=platform_discount,
        restaurant_discount=restaurant_discount,
    )

    try:
        db.add(order)
        db.flush()
        
        # ==========================================
        # RESERVE AUTOMATIC OFFER
        # ==========================================

        if offer_id:

            offer = (
                db.query(Offer)
                .filter(Offer.id == offer_id)
                .with_for_update()
                .first()
            )

            if not offer or not offer.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="This offer is no longer available."
                )

            if offer.start_at > now or offer.end_at < now:
                raise HTTPException(
                    status_code=400,
                    detail="This offer has expired."
                )

            # Check global usage limit again
            if (
                offer.usage_limit is not None
                and offer.usage_count >= offer.usage_limit
            ):
                raise HTTPException(
                    status_code=400,
                    detail="This offer has reached its usage limit."
                )

            # Check platform budget
            if offer.platform_budget is not None:

                available_budget = (
                    offer.platform_budget
                    - (offer.platform_spent or 0)
                    - (offer.platform_reserved or 0)
                )

                if platform_discount > available_budget:
                    raise HTTPException(
                        status_code=400,
                        detail="Offer budget is no longer available."
                    )

                offer.platform_reserved = (
                    (offer.platform_reserved or 0) + platform_discount
                )

            # Reserve offer usage
            offer.usage_count = (offer.usage_count or 0) + 1

            redemption = OfferRedemption(
                offer_id=offer.id,
                user_id=user.id,
                order_id=order.id,
                status="RESERVED",
                discount_amount=offer_discount,
                platform_contribution=platform_discount,
                restaurant_contribution=restaurant_discount,
            )

            db.add(redemption)

        amount_paise = rupees_to_paise(total)

        if request.payment_method == "COD":

            payment = Payment(
                order_id=order.id,
                method="COD",
                status="PENDING",
                provider="COD",
                amount_paise=amount_paise,
                currency="INR",
            )

            payment_details = {
                "method": "COD",
                "status": "PENDING",
                "amount": amount_paise,
                "currency": "INR",
                "message": "Pay cash when your order is delivered.",
            }

        else:

            razorpay_order = create_razorpay_order(
                amount_paise=amount_paise,
                receipt=order.id[:40],
                notes={"order_id": order.id},
            )

            payment = Payment(
                order_id=order.id,
                method="RAZORPAY",
                status="CREATED",
                provider="RAZORPAY",
                amount_paise=amount_paise,
                currency="INR",
                razorpay_order_id=razorpay_order["id"],
            )

            payment_details = {
                "method": "RAZORPAY",
                "status": "CREATED",
                "razorpay_key_id": settings.razorpay_key_id,
                "razorpay_order_id": razorpay_order["id"],
                "amount": razorpay_order["amount"],
                "currency": razorpay_order["currency"],
                "payment_id": payment.id,
            }

        db.add(payment)

        confirmation.used_at = now
        cart.status = "ordered"

        db.commit()
        db.refresh(order)
        db.refresh(payment)
    
    except HTTPException:
        db.rollback()
        raise
    
    except PaymentGatewayError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        logging.exception("Order placement failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to place order. Please try again.",
        )

    return {
        "message": "Order created successfully.",
        "order_id": order.id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "total": order.total,
        "payment": payment_details,
        "delivery_distance_km": order.delivery_distance_km,
        "peak_fee": order.peak_fee,
        "surge_fee": order.surge_fee,
        "items": [
            {
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            }
            for item in order.items
        ],
    }


# ==========================================
# TRACK ORDER
# ==========================================

@router.get("/orders/{order_id}/track")
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id,
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found.",
        )

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .first()
    )

    return {
        "order_id": order.id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "delivery_distance_km": order.delivery_distance_km,
        "peak_fee": order.peak_fee,
        "surge_fee": order.surge_fee,
        "offer_discount": int(order.offer_discount or 0),
        "offer_code": order.offer_code,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "created_at": (
            order.created_at.isoformat()
            if order.created_at else None
        ),
        "payment": {
            "method": payment.method,
            "status": payment.status,
            "amount": payment.amount_paise,
            "currency": payment.currency,
            "refund_status": payment.refund_status,
            "razorpay_refund_id": payment.razorpay_refund_id,
            "refunded_at": (
                payment.refunded_at.isoformat()
                if payment.refunded_at else None
            ),
        } if payment else None,
        "items": [
            {
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            }
            for item in order.items
        ],
    }


# ==========================================
# CANCEL ORDER
# ==========================================

@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id,
        )
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found.",
        )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Order is already cancelled.",
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled when status is {order.status}.",
        )

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .with_for_update()
        .first()
    )

    refund_details = None

    try:
        # ==========================================
        # HANDLE PAID RAZORPAY PAYMENT
        # ==========================================

        if payment and payment.status == "PAID":

            if (
                payment.method != "RAZORPAY"
                or not payment.razorpay_payment_id
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Unable to refund this payment automatically.",
                )

            if payment.refund_status == "PROCESSED":
                raise HTTPException(
                    status_code=400,
                    detail="This payment has already been refunded.",
                )

            if payment.refund_status == "FAILED":
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "The previous refund failed. "
                        "Please contact support before cancelling."
                    ),
                )

            # Do not create another refund if one is already pending.
            if payment.refund_status == "PENDING":

                if not payment.razorpay_refund_id:
                    raise HTTPException(
                        status_code=409,
                        detail="Refund is pending verification. Please contact support.",
                    )

                refund_details = {
                    "refund_id": payment.razorpay_refund_id,
                    "refund_status": "PENDING",
                }

            else:
                # Stable idempotency key for this order.
                refund_idempotency_key = hashlib.sha256(
                    f"order-refund:{order.id}".encode("utf-8")
                ).hexdigest()[:32]

                refund = create_razorpay_refund(
                    payment_id=payment.razorpay_payment_id,
                    amount_paise=payment.amount_paise,
                    idempotency_key=refund_idempotency_key,
                    receipt=order.id[:40],
                )

                razorpay_refund_status = refund["status"].upper()

                payment.razorpay_refund_id = refund["id"]
                payment.refund_status = razorpay_refund_status

                if razorpay_refund_status == "PROCESSED":
                    payment.status = "REFUNDED"
                    payment.refunded_at = datetime.now(timezone.utc)

                refund_details = {
                    "refund_id": refund["id"],
                    "refund_status": razorpay_refund_status,
                }

        elif payment and payment.status == "AUTHORIZED":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Payment is authorized but not captured yet. "
                    "Please wait for payment confirmation before cancelling."
                ),
            )

        # ==========================================
        # RELEASE RESERVED OFFER
        # ==========================================

        if order.offer_id:

            redemption = (
                db.query(OfferRedemption)
                .filter(
                    OfferRedemption.offer_id == order.offer_id,
                    OfferRedemption.order_id == order.id,
                )
                .with_for_update()
                .first()
            )

            if redemption and redemption.status == "RESERVED":

                offer = (
                    db.query(Offer)
                    .filter(Offer.id == order.offer_id)
                    .with_for_update()
                    .first()
                )

                if offer:

                    if offer.platform_budget is not None:
                        offer.platform_reserved = max(
                            0,
                            (offer.platform_reserved or 0)
                            - (redemption.platform_contribution or 0),
                        )

                    offer.usage_count = max(
                        0,
                        (offer.usage_count or 0) - 1,
                    )

                redemption.status = "RELEASED"
                redemption.released_at = datetime.now(timezone.utc)

        # ==========================================
        # CANCEL ORDER
        # ==========================================

        order.status = "CANCELLED"

        db.commit()
        db.refresh(order)

    except HTTPException:
        db.rollback()
        raise

    except PaymentGatewayError as exc:
        db.rollback()
        logging.exception("Razorpay refund failed")

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        logging.exception("Order cancellation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to cancel order.",
        )

    return {
        "message": "Order cancelled successfully.",
        "order_id": order.id,
        "status": order.status,
        "refund": refund_details,
    }