
import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.database import TestSessionLocal
from app.order_confirmation import validate_order_confirmation
from test_order_security import setup_test_data, create_confirmation


@pytest.fixture
def test_setup():
    db = TestSessionLocal()

    try:
        user, restaurant, dish, cart, item = setup_test_data(db)

        yield db, user, cart, item

    finally:
        db.rollback()
        db.close()


def test_invalid_confirmation_rejected(test_setup):
    db, user, cart, item = test_setup
    now = datetime.now(timezone.utc)

    with pytest.raises(ValueError):
        validate_order_confirmation(
            db, user, cart, str(uuid4()), now
        )


def test_expired_confirmation_rejected(test_setup):
    db, user, cart, item = test_setup
    now = datetime.now(timezone.utc)

    expired = create_confirmation(
        db, user, cart, now - timedelta(minutes=5)
    )

    with pytest.raises(ValueError):
        validate_order_confirmation(
            db, user, cart, expired.id, now
        )


def test_reused_confirmation_rejected(test_setup):
    db, user, cart, item = test_setup
    now = datetime.now(timezone.utc)

    used = create_confirmation(
        db,
        user,
        cart,
        now + timedelta(minutes=10),
        used_at=now
    )

    with pytest.raises(ValueError):
        validate_order_confirmation(
            db, user, cart, used.id, now
        )


def test_modified_cart_rejected(test_setup):
    db, user, cart, item = test_setup
    now = datetime.now(timezone.utc)

    confirmation = create_confirmation(
        db, user, cart, now + timedelta(minutes=10)
    )

    item.quantity = 2
    db.flush()

    with pytest.raises(ValueError):
        validate_order_confirmation(
            db, user, cart, confirmation.id, now
        )


def test_valid_confirmation_accepted(test_setup):
    db, user, cart, item = test_setup
    now = datetime.now(timezone.utc)

    confirmation = create_confirmation(
        db, user, cart, now + timedelta(minutes=10)
    )

    result = validate_order_confirmation(
        db, user, cart, confirmation.id, now
    )

    assert result.id == confirmation.id
