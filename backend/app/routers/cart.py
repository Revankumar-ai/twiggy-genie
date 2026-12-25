
import hashlib
import json
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.auth import get_current_user
from app.models.models import (
    User,
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation,
)

router = APIRouter(prefix="/api/cart", tags=["Cart"])


# Request model
class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)

class PlaceOrderRequest(BaseModel):
    confirmation_id: str


# Check dietary and allergen restrictions
def check_dietary_rules(user: User, dish: Dish):
    diet = (user.diet or "").lower()
    veg_type = (dish.veg_type or "").lower()

    # Vegetarian restrictions
    if diet in ["veg", "vegetarian", "jain"]:
        if veg_type not in ["veg", "vegetarian"]:
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your vegetarian diet."
            )

    # Jain restrictions
    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=400,
            detail="This dish is not Jain-friendly."
        )

    # Allergen restrictions
    user_allergens = user.allergens or []
    dish_allergens = dish.allergens or []

    normalized_user_allergens = {
        str(a).strip().lower() for a in user_allergens
    }

    normalized_dish_allergens = {
        str(a).strip().lower() for a in dish_allergens
    }

    matched_allergens = normalized_user_allergens.intersection(
        normalized_dish_allergens
    )

    if matched_allergens:
        raise HTTPException(
            status_code=400,
            detail=(
                "Dish contains your allergen(s): "
                + ", ".join(sorted(matched_allergens))
            )
        )


# Generate cart fingerprint
def create_cart_fingerprint(cart: Cart):
    cart_data = []

    for item in sorted(cart.items, key=lambda x: x.dish_id):
        cart_data.append({
            "dish_id": item.dish_id,
            "quantity": item.quantity,
            "price": float(item.dish.price),
        })

    raw_data = json.dumps(cart_data, sort_keys=True)

    return hashlib.sha256(
        raw_data.encode("utf-8")
    ).hexdigest()


# ADD DISH TO CART

@router.post("/add")
def add_to_cart(
    request: AddToCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Lock the user row first to serialize cart operations.
    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    dish = (
        db.query(Dish)
        .options(joinedload(Dish.restaurant))
        .filter(Dish.id == request.dish_id)
        .first()
    )

    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found.")

    restaurant = dish.restaurant

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found.")

    if not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is currently closed.")

    if restaurant.city.lower() != user.city.lower():
        raise HTTPException(status_code=400, detail="Restaurant is not available in your city.")

    check_dietary_rules(user, dish)

    # Lock the active cart after locking the user.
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
        cart = Cart(user_id=user.id, status="active")
        db.add(cart)
        db.flush()

    # Load cart items after acquiring the cart lock.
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
            )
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
        cart_item.quantity += request.quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity,
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Dish added to cart successfully.",
        "dish": dish.name,
        "quantity": cart_item.quantity,
        "cart_id": cart.id,
    }


# VIEW CART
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
            "items": [],
            "subtotal": 0,
        }

    items = []
    subtotal = 0

    for item in cart.items:
        dish = item.dish

        if not dish:
            continue

        line_total = float(dish.price) * item.quantity
        subtotal += line_total

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": float(dish.price),
            "line_total": line_total,
        })

    restaurant_id = (
        cart.items[0].dish.restaurant_id
        if cart.items and cart.items[0].dish
        else None
    )

    return {
        "cart_id": cart.id,
        "restaurant_id": restaurant_id,
        "items": items,
        "subtotal": subtotal,
    }


# PREVIEW ORDER - GENERATE CONFIRMATION ID

# PREVIEW ORDER - GENERATE CONFIRMATION ID
@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Lock user first.
    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    # Lock active cart.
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
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    db.refresh(cart)
    _ = cart.items

    if not cart.items:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    items = []
    subtotal = 0
    restaurant_ids = set()

    for item in cart.items:
        dish = item.dish

        if not dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in your cart is no longer available."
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
                detail="Restaurant is currently closed."
            )

        if restaurant.city.lower() != user.city.lower():
            raise HTTPException(
                status_code=400,
                detail="Restaurant is not available in your city."
            )

        check_dietary_rules(user, dish)

        line_total = float(dish.price) * item.quantity
        subtotal += line_total

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": float(dish.price),
            "line_total": line_total,
        })

    if len(restaurant_ids) != 1:
        raise HTTPException(
            status_code=400,
            detail="Your cart must contain dishes from exactly one restaurant."
        )

    if subtotal > user.default_budget:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Your cart total is ₹{subtotal:.2f}, "
                f"which exceeds your budget of ₹{user.default_budget:.2f}."
            )
        )

    fingerprint = create_cart_fingerprint(cart)

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        cart_fingerprint=fingerprint,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    return {
        "message": (
            "Order preview created. "
            "Please confirm before placing your order."
        ),
        "confirmation_id": confirmation.id,
        "expires_at": confirmation.expires_at.isoformat(),
        "cart_id": cart.id,
        "items": items,
        "subtotal": subtotal,
        "requires_confirmation": True,
    }



@router.post("/place-order")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Lock user first.
    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .first()
    )

    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    # Lock active cart.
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
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    db.refresh(cart)
    _ = cart.items

    if not cart.items:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    # Lock and validate confirmation.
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
        raise HTTPException(status_code=400, detail="Invalid confirmation ID.")

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="This confirmation ID has already been used."
        )

    now = datetime.now(timezone.utc)
    expires_at = confirmation.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="Confirmation ID has expired. Please preview your order again."
        )

    current_fingerprint = create_cart_fingerprint(cart)

    if current_fingerprint != confirmation.cart_fingerprint:
        raise HTTPException(
            status_code=400,
            detail="Your cart has changed. Please preview your order again."
        )

    subtotal = 0
    order_items = []
    restaurant_ids = set()

    for item in cart.items:
        dish = item.dish

        if not dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in your cart is no longer available."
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
                detail="Restaurant is currently closed."
            )

        if restaurant.city.lower() != user.city.lower():
            raise HTTPException(
                status_code=400,
                detail="Restaurant is not available in your city."
            )

        check_dietary_rules(user, dish)

        # Keep price calculation consistent with the preview.
        unit_price = float(dish.price)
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
            detail="Your cart must contain dishes from exactly one restaurant."
        )

    if subtotal > user.default_budget:
        raise HTTPException(
            status_code=400,
            detail="Your cart total exceeds your budget."
        )

    if not user.address:
        raise HTTPException(
            status_code=400,
            detail="Please add a delivery address before ordering."
        )

    restaurant_id = next(iter(restaurant_ids))
    delivery_fee = 0
    total = subtotal + delivery_fee

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
        delivery_address=user.address,
        items=order_items,
    )

    db.add(order)
    confirmation.used_at = now
    cart.status = "ordered"

    try:
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to place order. Please try again."
        )

    return {
        "message": "Order placed successfully!",
        "order_id": order.id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "total": order.total,
        "items": [
            {
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            }
            for item in order.items
        ],
    }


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
            Order.user_id == current_user.id
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return {
        "order_id": order.id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "created_at": order.created_at,
        "items": [
            {
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            }
            for item in order.items
        ],
    }


@router.post("/orders/{order_id}/advance")
def advance_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    statuses = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]

    current_index = statuses.index(order.status)

    if current_index == len(statuses) - 1:
        return {
            "order_id": order.id,
            "status": order.status,
            "message": "Order already delivered."
        }

    order.status = statuses[current_index + 1]
    db.commit()
    db.refresh(order)

    return {
        "order_id": order.id,
        "previous_status": statuses[current_index],
        "current_status": order.status,
        "message": "Order status updated successfully."
    }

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
            Order.user_id == current_user.id
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Order is already cancelled."
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled when status is {order.status}."
        )

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully.",
        "order_id": order.id,
        "status": order.status
    }
