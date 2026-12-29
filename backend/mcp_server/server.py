import os
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.order_confirmation import validate_order_confirmation
from app.routers.cart import (
    check_dietary_rules,
    create_cart_fingerprint,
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
)

from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import joinedload


# ==========================================
# CUSTOMER TOKEN VERIFICATION
# ==========================================

class CustomerTokenVerifier(TokenVerifier):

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
def preview_order() -> dict:
    """Preview the customer's cart and generate an order confirmation ID."""

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Customer authentication required")

    db = SessionLocal()

    try:
        # Lock customer row first to serialize cart operations.

        user = (
            db.query(User)
            .filter(User.api_token == access_token.token)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("Customer not found")

        # Lock active cart before reading its items.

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

        # Load items after acquiring the cart lock.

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

            line_total = float(dish.price) * item.quantity
            subtotal += line_total

            items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": float(dish.price),
                "line_total": line_total
            })

        if len(restaurant_ids) != 1:
            raise ValueError(
                "Your cart must contain dishes from exactly one restaurant."
            )

        # Check customer's budget.

        if subtotal > user.default_budget:
            raise ValueError(
                f"Your cart total is ₹{subtotal:.2f}, "
                f"which exceeds your budget of ₹{user.default_budget:.2f}."
            )

        # Generate fingerprint while cart is locked.

        fingerprint = create_cart_fingerprint(cart)

        confirmation = OrderConfirmation(
            user_id=user.id,
            cart_id=cart.id,
            cart_fingerprint=fingerprint,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)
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
            "delivery_fee": 0,
            "total": subtotal,
            "requires_confirmation": True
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
def place_order(confirmation_id: str) -> dict:
    """Place an order only after receiving a valid customer confirmation ID."""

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

        # Load cart items after acquiring the lock.

        db.refresh(cart)
        _ = cart.items

        if not cart.items:
            raise ValueError("Your cart is empty.")

        now = datetime.now(timezone.utc)

        # Validate confirmation.

        confirmation = validate_order_confirmation(
            db=db,
            user=user,
            cart=cart,
            confirmation_id=confirmation_id,
            now=now,
        )

        subtotal = 0
        order_items = []

        for item in cart.items:

            dish = item.dish

            if not dish:
                raise ValueError(
                    "A dish in your cart is no longer available."
                )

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

            subtotal += int(dish.price) * item.quantity

            order_items.append(
                OrderItem(
                    dish_id=dish.id,
                    dish_name=dish.name,
                    unit_price=int(dish.price),
                    quantity=item.quantity
                )
            )

        if not user.address:
            raise ValueError(
                "Please add a delivery address before ordering."
            )

        restaurant_ids = {
            item.dish.restaurant_id
            for item in cart.items
        }

        if len(restaurant_ids) != 1:
            raise ValueError(
                "Your cart must contain dishes from exactly one restaurant."
            )

        delivery_fee = 0
        total = subtotal + delivery_fee

        restaurant_id = next(iter(restaurant_ids))

        order = Order(
            user_id=user.id,
            restaurant_id=restaurant_id,
            status="PLACED",
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=total,
            delivery_address=user.address,
            items=order_items
        )

        db.add(order)

        # Consume confirmation and close cart atomically.

        confirmation.used_at = now
        cart.status = "ordered"

        db.commit()
        db.refresh(order)

        return {
            "message": "Order placed successfully!",
            "order_id": str(order.id),
            "status": order.status,
            "subtotal": order.subtotal,
            "delivery_fee": order.delivery_fee,
            "total": order.total,
            "items": [
                {
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price
                }
                for item in order.items
            ]
        }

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
