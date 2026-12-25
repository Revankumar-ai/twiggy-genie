from app.order_confirmation import validate_order_confirmation
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.database import TestSessionLocal
from app.models.models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    OrderConfirmation,
)
from app.routers.cart import create_cart_fingerprint


def setup_test_data(db):
    """Create dummy customer, restaurant, dish and cart."""

    user = User(
        id=str(uuid4()),
        api_token="test-security-token",
        email="security-test@example.com",
        full_name="Security Test User",
        city="Hyderabad",
        diet="veg",
        allergens=[],
        address={"street": "Test Street", "city": "Hyderabad"},
    )

    restaurant = Restaurant(
        id="TEST001",
        name="Security Test Restaurant",
        city="Hyderabad",
        cuisine="South Indian",
        description="Test restaurant",
        lat=17.385,
        lng=78.4867,
        rating=4.5,
        open_hours="09:00-22:00",
        is_open=True,
        price_band=2,
    )

    dish = Dish(
        id="TEST001",
        restaurant_id="TEST001",
        name="Test Masala Dosa",
        veg_type="veg",
        jain_friendly=True,
        spice_level=1,
        allergens=[],
        price=100,
        prep_minutes=15,
        rating=4.5,
    )

    db.add_all([user, restaurant, dish])
    db.flush()

    cart = Cart(
        id=str(uuid4()),
        user_id=user.id,
        status="active",
    )

    db.add(cart)
    db.flush()

    item = CartItem(
        id=str(uuid4()),
        cart_id=cart.id,
        dish_id=dish.id,
        quantity=1,
    )

    db.add(item)
    db.flush()

    return user, restaurant, dish, cart, item


def create_confirmation(db, user, cart, expires_at, used_at=None):
    confirmation = OrderConfirmation(
        id=str(uuid4()),
        user_id=user.id,
        cart_id=cart.id,
        cart_fingerprint=create_cart_fingerprint(cart),
        expires_at=expires_at,
        used_at=used_at,
    )

    db.add(confirmation)
    db.flush()

    return confirmation



def main():
    db = TestSessionLocal()

    try:
        print("\n========== ORDER SECURITY TESTS ==========")

        user, restaurant, dish, cart, item = setup_test_data(db)

        now = datetime.now(timezone.utc)

        # TEST 1: Invalid confirmation
        print("\nTEST 1: Invalid confirmation ID")

        try:
            validate_order_confirmation(
                db, user, cart, str(uuid4()), now
            )
            print("FAIL: Invalid confirmation accepted")
        except ValueError:
            print("PASS: Invalid confirmation rejected")

        # TEST 2: Expired confirmation
        print("\nTEST 2: Expired confirmation")

        expired = create_confirmation(
            db, user, cart, now - timedelta(minutes=5)
        )

        try:
            validate_order_confirmation(
                db, user, cart, expired.id, now
            )
            print("FAIL: Expired confirmation accepted")
        except ValueError:
            print("PASS: Expired confirmation rejected")

        # TEST 3: Reused confirmation
        print("\nTEST 3: Reused confirmation")

        used = create_confirmation(
            db, user, cart,
            now + timedelta(minutes=10),
            used_at=now
        )

        try:
            validate_order_confirmation(
                db, user, cart, used.id, now
            )
            print("FAIL: Reused confirmation accepted")
        except ValueError:
            print("PASS: Reused confirmation rejected")

        # TEST 4: Modified cart
        print("\nTEST 4: Modified cart")

        valid = create_confirmation(
            db, user, cart, now + timedelta(minutes=10)
        )

        item.quantity = 2
        db.flush()

        try:
            validate_order_confirmation(
                db, user, cart, valid.id, now
            )
            print("FAIL: Modified cart accepted")
        except ValueError:
            print("PASS: Modified cart rejected")
        
                # TEST 5: Valid confirmation with unchanged cart
        print("\nTEST 5: Valid confirmation")

        valid_confirmation = create_confirmation(
            db,
            user,
            cart,
            now + timedelta(minutes=10)
        )

        try:
            result = validate_order_confirmation(
                db,
                user,
                cart,
                valid_confirmation.id,
                now
            )

            print(
                "PASS: Valid confirmation accepted"
                if result.id == valid_confirmation.id
                else "FAIL: Incorrect confirmation returned"
            )

        except ValueError as error:
            print("FAIL:", error)
        
        print("\n========== TEST SUMMARY ==========")
        print("Security validation tests completed.")
        print("No real customer database was used.")
        print("No order was placed.")

    except Exception as error:
        print("\nTEST ERROR:", error)

    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()
