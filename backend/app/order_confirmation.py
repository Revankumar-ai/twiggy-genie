
from datetime import datetime, timezone

from app.models.models import OrderConfirmation
from app.routers.cart import create_cart_fingerprint


def validate_order_confirmation(
    db,
    user,
    cart,
    confirmation_id,
    now=None
):
    """Validate an order confirmation without placing an order."""

    if now is None:
        now = datetime.now(timezone.utc)

    confirmation = (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.cart_id == cart.id
        )
        .with_for_update()
        .first()
    )

    if not confirmation:
        raise ValueError("Invalid confirmation ID.")

    if confirmation.used_at is not None:
        raise ValueError("This confirmation ID has already been used.")

    expires_at = confirmation.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise ValueError(
            "Confirmation ID has expired. Please preview your order again."
        )

    current_fingerprint = create_cart_fingerprint(cart)

    if current_fingerprint != confirmation.cart_fingerprint:
        raise ValueError(
            "Your cart has changed. Please preview your order again."
        )

    return confirmation
