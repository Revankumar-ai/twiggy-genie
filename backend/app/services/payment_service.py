
import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.config import settings


RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


class PaymentGatewayError(Exception):
    """Raised when Razorpay configuration or API calls fail."""


def require_razorpay_config() -> tuple[str, str]:
    """Return server-side Razorpay credentials."""

    key_id = settings.razorpay_key_id
    key_secret = settings.razorpay_key_secret

    if not key_id or not key_secret:
        raise PaymentGatewayError(
            "Razorpay is not configured. Add test credentials to backend/.env."
        )

    return key_id, key_secret


def rupees_to_paise(amount_rupees: int | float | str) -> int:
    """Convert rupees into paise without floating-point rounding errors."""

    try:
        amount = Decimal(str(amount_rupees))
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid payment amount.")

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")

    paise = amount * Decimal("100")

    if paise != paise.to_integral_value():
        raise ValueError("Payment amount cannot have fractions smaller than one paise.")

    return int(paise)


def create_razorpay_order(
    amount_paise: int,
    receipt: str,
    notes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Create a Razorpay order using server-side credentials.

    The returned Razorpay order ID must be stored in the database.
    """

    key_id, key_secret = require_razorpay_config()

    if not isinstance(amount_paise, int) or amount_paise <= 0:
        raise ValueError("Amount must be a positive integer in paise.")

    if not receipt or len(receipt) > 40:
        raise ValueError("Receipt must contain 1 to 40 characters.")

    payload = {
        "amount": amount_paise,
        "currency": "INR",
        "receipt": receipt,
        "notes": notes or {},
    }

    try:
        response = httpx.post(
            RAZORPAY_ORDERS_URL,
            json=payload,
            auth=(key_id, key_secret),
            timeout=20.0,
        )
        response.raise_for_status()
        result = response.json()

    except httpx.HTTPStatusError as exc:
        raise PaymentGatewayError(
            f"Razorpay rejected the order request (HTTP {exc.response.status_code})."
        ) from exc

    except httpx.RequestError as exc:
        raise PaymentGatewayError(
            "Could not connect to Razorpay. Please try again."
        ) from exc

    except ValueError as exc:
        raise PaymentGatewayError(
            "Razorpay returned an invalid response."
        ) from exc

    if (
        not isinstance(result, dict)
        or not result.get("id")
        or result.get("amount") != amount_paise
        or result.get("currency") != "INR"
    ):
        raise PaymentGatewayError(
            "Razorpay returned an unexpected order response."
        )

    return result


def verify_checkout_signature(
    server_order_id: str,
    payment_id: str,
    received_signature: str,
) -> bool:
    """
    Verify Razorpay Checkout's payment signature.

    server_order_id must come from our database, not directly
    from an untrusted frontend request.
    """

    _, key_secret = require_razorpay_config()

    if not server_order_id or not payment_id or not received_signature:
        return False

    message = f"{server_order_id}|{payment_id}".encode("utf-8")

    expected_signature = hmac.new(
        key_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        received_signature,
    )


def verify_webhook_signature(
    raw_body: bytes,
    received_signature: str,
) -> bool:
    """Verify the signature against the original webhook request body."""

    webhook_secret = settings.razorpay_webhook_secret

    if not webhook_secret:
        raise PaymentGatewayError(
            "Razorpay webhook secret is not configured."
        )

    if not raw_body or not received_signature:
        return False

    expected_signature = hmac.new(
        webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        received_signature,
    )

def fetch_razorpay_payment(payment_id: str) -> dict[str, Any]:
    """Fetch payment details directly from Razorpay."""

    key_id, key_secret = require_razorpay_config()

    if not payment_id:
        raise ValueError("Payment ID is required.")

    try:
        response = httpx.get(
            f"https://api.razorpay.com/v1/payments/{payment_id}",
            auth=(key_id, key_secret),
            timeout=20.0,
        )
        response.raise_for_status()
        result = response.json()

    except httpx.HTTPStatusError as exc:
        raise PaymentGatewayError(
            f"Could not verify payment with Razorpay (HTTP {exc.response.status_code})."
        ) from exc

    except httpx.RequestError as exc:
        raise PaymentGatewayError(
            "Could not connect to Razorpay to verify payment."
        ) from exc

    except ValueError as exc:
        raise PaymentGatewayError(
            "Razorpay returned an invalid payment response."
        ) from exc

    if not isinstance(result, dict) or not result.get("id"):
        raise PaymentGatewayError(
            "Razorpay returned unexpected payment details."
        )

    return result

def create_razorpay_refund(
    payment_id: str,
    amount_paise: int,
    idempotency_key: str,
    receipt: str,
) -> dict[str, Any]:
    """Create a full or partial refund through Razorpay."""

    key_id, key_secret = require_razorpay_config()

    if not payment_id:
        raise ValueError("Razorpay payment ID is required.")

    if not isinstance(amount_paise, int) or amount_paise <= 0:
        raise ValueError("Refund amount must be positive.")

    if not idempotency_key or len(idempotency_key) < 10:
        raise ValueError("A valid refund idempotency key is required.")

    if not receipt:
        raise ValueError("Refund receipt is required.")

    payload = {
        "amount": amount_paise,
        "receipt": receipt,
        "notes": {
            "reason": "Customer order cancellation",
        },
    }

    try:
        response = httpx.post(
            f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
            json=payload,
            auth=(key_id, key_secret),
            headers={
                "X-Refund-Idempotency": idempotency_key,
            },
            timeout=20.0,
        )

        response.raise_for_status()
        result = response.json()

    except httpx.HTTPStatusError as exc:
        raise PaymentGatewayError(
            f"Razorpay refund request failed (HTTP {exc.response.status_code})."
        ) from exc

    except httpx.RequestError as exc:
        raise PaymentGatewayError(
            "Could not connect to Razorpay to process the refund."
        ) from exc

    except ValueError as exc:
        raise PaymentGatewayError(
            "Razorpay returned an invalid refund response."
        ) from exc

    if (
        not isinstance(result, dict)
        or not result.get("id")
        or result.get("payment_id") != payment_id
        or result.get("amount") != amount_paise
        or result.get("status") not in [
            "pending",
            "processed",
        ]
    ):
        raise PaymentGatewayError(
            "Razorpay returned unexpected refund details."
        )

    return result