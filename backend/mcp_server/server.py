import os
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.services.offer_service import find_best_order_offer

from app.order_confirmation import validate_order_confirmation
from app.routers.cart import (
    check_dietary_rules,
    create_cart_fingerprint,
    calculate_delivery_fee,
    calculate_peak_fee,
    calculate_surge_fee,
)

from app.database import SessionLocal

from app.models.models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    OrderConfirmation,
    Order,
    OrderItem,
    DeliveryAssignment,
    Payment,
    Offer,
    OfferRedemption,
)

from app.config import settings

from app.services.payment_service import (
    create_razorpay_order,
    rupees_to_paise,
    PaymentGatewayError,
)
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import joinedload


# ==========================================
# CUSTOMER TOKEN VERIFICATION
# ==========================================

class CustomerTokenVerifier:

    async def verify_token(self, token: str) -> AccessToken | None:

        db = SessionLocal()

        try:
            user = db.query(User).filter(
                User.api_token == token
            ).first()

            if not user:
                return None

            return AccessToken(
                token=token,
                client_id=str(user.id),
                scopes=["customer"],
                subject=str(user.id),
            )

        finally:
            db.close()


# ==========================================
# MCP SERVER CONFIGURATION
# ==========================================

mcp = FastMCP(
    name="Twiggy Genie",
    token_verifier=CustomerTokenVerifier(),
    auth=AuthSettings(
        issuer_url=os.getenv("RENDER_EXTERNAL_URL", "http://127.0.0.1:8001"),
        resource_server_url=os.getenv("RENDER_EXTERNAL_URL", "http://127.0.0.1:8001"),
    ),
    host="0.0.0.0",
    port=int(os.getenv("PORT", "8001")),
    json_response=True,
    stateless_http=True,
)


# ==========================================
# HEALTH CHECK
# ==========================================

@mcp.tool()
def health_check() -> dict:
    """Check whether the Twiggy Genie MCP server is running."""

    return {
        "status": "healthy",
        "service": "Twiggy Genie MCP Server",
    }
    
@mcp.custom_route("/health", methods=["GET"])
async def public_health_check(request):
    return JSONResponse({
        "status": "ok",
        "service": "Twiggy Genie MCP"
    })


# ==========================================
# CUSTOMER BUDGET MANAGEMENT
# ==========================================

@mcp.tool()
def get_my_budget() -> dict:
    """Get the authenticated customer's current saved food-ordering budget."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        return {
            "success": True,
            "budget": user.default_budget,
            "currency": "INR",
            "message": f"Your current budget is ₹{user.default_budget}."
        }

    finally:
        db.close()


@mcp.tool()
def update_my_budget(budget: int) -> dict:
    """Update the authenticated customer's saved food-ordering budget in rupees."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
        raise ValueError("Budget must be a positive whole number in rupees.")

    db = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        old_budget = user.default_budget
        user.default_budget = budget

        db.commit()
        db.refresh(user)

        return {
            "success": True,
            "previous_budget": old_budget,
            "budget": user.default_budget,
            "currency": "INR",
            "message": f"Your budget has been updated to ₹{user.default_budget}."
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

# ==========================================
# RESTAURANT SEARCH
# ==========================================

@mcp.tool()
def search_restaurants(
    cuisine: str | None = None,
    min_rating: float = 0,
    is_open: bool = True,
) -> dict:
    """Search restaurants in the authenticated customer's registered city."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        query = db.query(Restaurant).filter(
            Restaurant.city.ilike(user.city)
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
                    "price_band": restaurant.price_band,
                }
                for restaurant in restaurants
            ],
        }

    finally:
        db.close()


# ==========================================
# GET RESTAURANT MENU
# ==========================================

@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get the available menu for a restaurant in the authenticated customer's city."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id,
            Restaurant.city.ilike(user.city)
        ).first()

        if not restaurant:
            raise ValueError("Restaurant not found in your city")

        dishes = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id,
            Dish.is_available == True
        ).all()

        safe_dishes = []

        for dish in dishes:
            try:
                check_dietary_rules(user, dish)
                safe_dishes.append(dish)
            except Exception:
                continue

        return {
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "count": len(safe_dishes),
            "menu": [
                {
                    "dish_id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "price": dish.price,
                    "rating": dish.rating,
                    "prep_minutes": dish.prep_minutes,
                    "allergens": dish.allergens
                }
                for dish in safe_dishes
            ]
        }

    finally:
        db.close()


# ==========================================
# ADD TO CART
# ==========================================

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish safely to the authenticated customer's cart."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    if quantity < 1 or quantity > 50:
        raise ValueError("Quantity must be between 1 and 50")

    db = SessionLocal()

    try:
        # Lock the customer row first.
        # This serializes cart operations for the same customer,
        # even when no active cart exists.

        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        dish = db.query(Dish).filter(
            Dish.id == dish_id
        ).first()

        if not dish:
            raise ValueError("This dish is currently unavailable.")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant:
            raise ValueError("Restaurant not found")

        if not restaurant.is_open:
            raise ValueError("Restaurant is currently closed")

        if restaurant.city.lower() != user.city.lower():
            raise ValueError("Restaurant is not available in your city")

        try:
            check_dietary_rules(user, dish)

        except Exception as exc:
            raise ValueError(
                str(exc.detail) if hasattr(exc, "detail") else str(exc)
            )

        # Lock the existing active cart.

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active"
            )
            .with_for_update()
            .first()
        )

        # Create a cart only when one does not exist.

        if not cart:
            cart = Cart(
                user_id=user.id,
                status="active"
            )

            db.add(cart)
            db.flush()

        # Prevent adding dishes from another restaurant.

        else:
            existing_items = db.query(CartItem).filter(
                CartItem.cart_id == cart.id
            ).all()

            for item in existing_items:

                existing_dish = db.query(Dish).filter(
                    Dish.id == item.dish_id
                ).first()

                if (
                    existing_dish
                    and existing_dish.restaurant_id != restaurant.id
                ):
                    raise ValueError(
                        "Your cart already contains items from another restaurant."
                    )

        # Find an existing cart item.

        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        ).first()

        if cart_item:

            if cart_item.quantity + quantity > 50:
                raise ValueError("Maximum quantity per dish is 50")

            cart_item.quantity += quantity

        else:

            cart_item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity
            )

            db.add(cart_item)

        db.commit()
        db.refresh(cart_item)

        return {
            "message": "Dish added to cart successfully",
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": float(dish.price),
            "cart_id": str(cart.id)
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# VIEW CART
# ==========================================

@mcp.tool()
def view_cart() -> dict:
    """View the authenticated customer's active shopping cart."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active"
        ).first()

        if not cart:
            return {
                "message": "Your cart is empty",
                "items": [],
                "subtotal": 0
            }

        items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        cart_items = []
        subtotal = 0

        for item in items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if dish:

                item_total = float(dish.price) * item.quantity
                subtotal += item_total

                cart_items.append({
                    "dish_id": dish.id,
                    "dish_name": dish.name,
                    "quantity": item.quantity,
                    "unit_price": float(dish.price),
                    "total": item_total
                })

        return {
            "cart_id": str(cart.id),
            "item_count": len(cart_items),
            "items": cart_items,
            "subtotal": subtotal
        }

    finally:
        db.close()


# ==========================================
# UPDATE CART QUANTITY
# ==========================================

@mcp.tool()
def update_cart_quantity(dish_id: str, quantity: int) -> dict:
    """Update the quantity of a dish in the customer's active cart."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    if quantity < 1 or quantity > 50:
        raise ValueError("Quantity must be between 1 and 50")

    db = SessionLocal()

    try:
        # Lock customer row first.

        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        # Lock active cart.

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active"
            )
            .with_for_update()
            .first()
        )

        if not cart:
            raise ValueError("Your cart is empty.")

        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id
        ).first()

        if not cart_item:
            raise ValueError("Dish not found in your cart.")

        cart_item.quantity = quantity

        db.commit()
        db.refresh(cart_item)

        return {
            "message": "Cart quantity updated successfully",
            "dish_id": dish_id,
            "quantity": cart_item.quantity
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# REMOVE FROM CART
# ==========================================

@mcp.tool()
def remove_from_cart(dish_id: str) -> dict:
    """Remove a dish from the authenticated customer's active cart."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        # Lock customer row first.

        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        # Lock active cart.

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active"
            )
            .with_for_update()
            .first()
        )

        if not cart:
            raise ValueError("Your cart is empty.")

        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id
        ).first()

        if not cart_item:
            raise ValueError("Dish not found in your cart.")

        db.delete(cart_item)
        db.commit()

        return {
            "message": "Dish removed from cart successfully",
            "dish_id": dish_id
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# PREVIEW ORDER
# ==========================================

@mcp.tool()
def preview_order(coupon_code: str | None = None) -> dict:
    """Calculate the complete order bill and generate a confirmation ID."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active"
            )
            .with_for_update()
            .first()
        )

        if not cart:
            raise ValueError("Your cart is empty.")

        db.refresh(cart)
        _ = cart.items

        if not cart.items:
            raise ValueError("Your cart is empty.")

        items = []
        subtotal = 0
        restaurant_ids = set()

        for item in cart.items:
            dish = item.dish

            if not dish:
                raise ValueError(
                    "A dish in your cart is no longer available."
                )

            if not dish.is_available:
                raise ValueError(
                    f"{dish.name} is currently unavailable."
                )

            restaurant_ids.add(dish.restaurant_id)

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                raise ValueError("Restaurant is currently closed.")

            if restaurant.city.lower() != user.city.lower():
                raise ValueError(
                    "Restaurant is not available in your city."
                )

            try:
                check_dietary_rules(user, dish)
            except Exception as exc:
                raise ValueError(
                    str(exc.detail)
                    if hasattr(exc, "detail")
                    else str(exc)
                )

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
            raise ValueError(
                "Your cart must contain dishes from exactly one restaurant."
            )

        restaurant_id = next(iter(restaurant_ids))

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if not restaurant:
            raise ValueError("Restaurant not found.")

        if not user.address:
            raise ValueError(
                "Please add your delivery address before ordering."
            )

        # Calculate actual delivery distance and delivery fee.
        delivery_distance_km, delivery_fee = calculate_delivery_fee(
            restaurant,
            user.address,
        )

        peak_fee = calculate_peak_fee()
        surge_fee = calculate_surge_fee(db)

        now = datetime.now(timezone.utc)

        # Find the best eligible automatic delivery offer.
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
            raise ValueError(
                f"Your total bill is ₹{total}, "
                f"which exceeds your budget of ₹{user.default_budget}."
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
            expires_at=now + timedelta(minutes=10),
        )

        db.add(confirmation)
        db.commit()
        db.refresh(confirmation)

        return {
            "message": "Order preview created. Please confirm before placing your order.",
            "confirmation_id": str(confirmation.id),
            "expires_at": confirmation.expires_at.isoformat(),
            "cart_id": str(cart.id),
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

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# PLACE ORDER
# ==========================================

@mcp.tool()
def place_order(
    confirmation_id: str,
    payment_method: str,
) -> dict:
    """Place a confirmed order using COD or Razorpay."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    payment_method = payment_method.strip().upper()

    if payment_method not in ["COD", "RAZORPAY"]:
        raise ValueError("Payment method must be COD or RAZORPAY.")

    db = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active"
            )
            .with_for_update()
            .first()
        )

        if not cart:
            raise ValueError("Your cart is empty.")

        db.refresh(cart)
        _ = cart.items

        if not cart.items:
            raise ValueError("Your cart is empty.")

        now = datetime.now(timezone.utc)

        confirmation = validate_order_confirmation(
            db=db,
            user=user,
            cart=cart,
            confirmation_id=confirmation_id,
            now=now,
        )

        subtotal = 0
        order_items = []
        restaurant_ids = set()

        for item in cart.items:
            dish = item.dish

            if not dish:
                raise ValueError(
                    "A dish in your cart is no longer available."
                )

            if not dish.is_available:
                raise ValueError(
                    f"{dish.name} is currently unavailable."
                )

            restaurant_ids.add(dish.restaurant_id)

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                raise ValueError("Restaurant is currently closed.")

            if restaurant.city.lower() != user.city.lower():
                raise ValueError(
                    "Restaurant is not available in your city."
                )

            try:
                check_dietary_rules(user, dish)
            except Exception as exc:
                raise ValueError(
                    str(exc.detail)
                    if hasattr(exc, "detail")
                    else str(exc)
                )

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
            raise ValueError(
                "Your cart must contain dishes from exactly one restaurant."
            )

        if not user.address:
            raise ValueError(
                "Please add a delivery address before ordering."
            )

        restaurant_id = next(iter(restaurant_ids))

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if not restaurant:
            raise ValueError("Restaurant not found.")

        # Use the exact charges saved in the preview.
        delivery_distance_km = confirmation.delivery_distance_km
        delivery_fee = confirmation.delivery_fee
        peak_fee = confirmation.peak_fee
        surge_fee = confirmation.surge_fee
        total = confirmation.total

        offer_id = confirmation.offer_id
        offer_discount = int(confirmation.offer_discount or 0)
        platform_discount = int(confirmation.platform_discount or 0)
        restaurant_discount = int(confirmation.restaurant_discount or 0)

        if subtotal != confirmation.subtotal:
            raise ValueError(
                "Cart subtotal changed. Please preview your order again."
            )

        # Verify the current delivery distance and fee.
        current_distance_km, current_delivery_fee = calculate_delivery_fee(
            restaurant,
            user.address,
        )

        if (
            current_distance_km != delivery_distance_km
            or current_delivery_fee != delivery_fee
        ):
            raise ValueError(
                "Delivery details changed. Please preview your order again."
            )

        if total > user.default_budget:
            raise ValueError(
                "Your confirmed order total exceeds your budget."
            )

        commission_rate = 10.0
        commission_amount = int(
            round(subtotal * commission_rate / 100)
        )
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
            offer_code=confirmation.offer_code,
            offer_target=confirmation.offer_target,
            offer_discount=offer_discount,
            platform_discount=platform_discount,
            restaurant_discount=restaurant_discount,
        )

        db.add(order)
        db.flush()

        # Reserve the automatic offer, if one was applied.
        if offer_id:
            offer = (
                db.query(Offer)
                .filter(Offer.id == offer_id)
                .with_for_update()
                .first()
            )

            if not offer or not offer.is_active:
                raise ValueError(
                    "This offer is no longer available."
                )

            if offer.start_at > now or offer.end_at < now:
                raise ValueError("This offer has expired.")

            if (
                offer.usage_limit is not None
                and offer.usage_count >= offer.usage_limit
            ):
                raise ValueError(
                    "This offer has reached its usage limit."
                )

            if offer.platform_budget is not None:
                available_budget = (
                    offer.platform_budget
                    - (offer.platform_spent or 0)
                    - (offer.platform_reserved or 0)
                )

                if platform_discount > available_budget:
                    raise ValueError(
                        "Offer budget is no longer available."
                    )

                offer.platform_reserved = (
                    (offer.platform_reserved or 0)
                    + platform_discount
                )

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

        # Create the payment record.
        amount_paise = rupees_to_paise(total)

        if payment_method == "COD":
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
            }

        db.add(payment)

        # Consume confirmation and close cart.
        confirmation.used_at = now
        cart.status = "ordered"

        db.commit()
        db.refresh(order)
        db.refresh(payment)

        return {
            "message": "Order created successfully.",
            "order_id": str(order.id),
            "status": order.status,
            "subtotal": order.subtotal,
            "delivery_distance_km": order.delivery_distance_km,
            "delivery_fee": order.delivery_fee,
            "peak_fee": order.peak_fee,
            "surge_fee": order.surge_fee,
            "offer_discount": order.offer_discount,
            "total": order.total,
            "payment": payment_details,
            "items": [
                {
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                }
                for item in order.items
            ],
        }

    except PaymentGatewayError as exc:
        db.rollback()
        raise ValueError(str(exc))

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
        
# ==========================================
# TRACK ORDER
# ==========================================

@mcp.tool()
def track_order(order_id: str) -> dict:
    """
    Track an order belonging to the authenticated customer.

    Includes:
    - Current order status.
    - Order items and total.
    - Delivery assignment status.
    - Delivery partner name.
    - Pickup and delivery timestamps.
    """

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        # Load order, items, delivery assignment and partner.

        order = (
            db.query(Order)
            .options(
                joinedload(Order.items),
                joinedload(Order.delivery_assignment)
                .joinedload(DeliveryAssignment.partner)
            )
            .filter(
                Order.id == order_id,
                Order.user_id == user.id
            )
            .first()
        )

        if not order:
            raise ValueError("Order not found.")

        assignment = order.delivery_assignment

        delivery = None

        if assignment:

            delivery = {
                "assignment_status": assignment.status,

                "partner_name": (
                    assignment.partner.full_name
                    if assignment.partner else None
                ),

                "picked_up_at": (
                    assignment.picked_up_at.isoformat()
                    if assignment.picked_up_at else None
                ),

                "delivered_at": (
                    assignment.delivered_at.isoformat()
                    if assignment.delivered_at else None
                )
            }

        return {
            "order_id": str(order.id),
            "status": order.status,
            "subtotal": order.subtotal,
            "delivery_fee": order.delivery_fee,
            "peak_fee": order.peak_fee,
            "surge_fee": order.surge_fee,

            # Offer details
            "offer_discount": int(order.offer_discount or 0),
            "offer_code": order.offer_code,

            "total": order.total,
            "delivery_address": order.delivery_address,

            "created_at": (
                order.created_at.isoformat()
                if order.created_at else None
            ),

            "items": [
                {
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                }
                for item in order.items
            ],

            "delivery": delivery
        }

    finally:
        db.close()


# ==========================================
# CANCEL ORDER
# ==========================================

@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an order if its status is PLACED or ACCEPTED."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.api_token == access_token.token
        ).first()

        if not user:
            raise ValueError("Customer not found")

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if not order:
            raise ValueError("Order not found.")

        if order.status == "CANCELLED":
            raise ValueError("Order is already cancelled.")

        if order.status not in ["PLACED", "ACCEPTED"]:
            raise ValueError(
                f"Order cannot be cancelled when status is {order.status}."
            )

        order.status = "CANCELLED"

        db.commit()
        db.refresh(order)

        return {
            "message": "Order cancelled successfully.",
            "order_id": str(order.id),
            "status": order.status
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    mcp.run(transport="streamable-http")
