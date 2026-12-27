from datetime import datetime, timezone
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.models import (
    User,
    Order,
    Payment,
    PaymentWebhookEvent,
)

from app.services.payment_service import (
    PaymentGatewayError,
    verify_checkout_signature,
    fetch_razorpay_payment,
    verify_webhook_signature,
)


router = APIRouter(
    prefix="/api/payments",
    tags=["Payments"],
)


class VerifyPaymentRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=36)
    razorpay_order_id: str = Field(min_length=1, max_length=100)
    razorpay_payment_id: str = Field(min_length=1, max_length=100)
    razorpay_signature: str = Field(min_length=1, max_length=256)


@router.post("/verify")
def verify_payment(
    request: VerifyPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == request.order_id,
            Order.user_id == current_user.id,
        )
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .with_for_update()
        .first()
    )

    if not payment or payment.method != "RAZORPAY":
        raise HTTPException(
            status_code=404,
            detail="Razorpay payment record not found.",
        )

    if payment.razorpay_order_id != request.razorpay_order_id:
        raise HTTPException(
            status_code=400,
            detail="Razorpay order ID does not match our records.",
        )

    if (
        payment.status == "PAID"
        and payment.signature_verified
        and payment.razorpay_payment_id == request.razorpay_payment_id
    ):
        return {
            "message": "Payment was already verified.",
            "order_id": order.id,
            "payment_status": payment.status,
            "order_status": order.status,
        }

    if payment.status == "PAID":
        raise HTTPException(
            status_code=409,
            detail="This order already has a different successful payment.",
        )

    try:
        signature_valid = verify_checkout_signature(
            server_order_id=payment.razorpay_order_id,
            payment_id=request.razorpay_payment_id,
            received_signature=request.razorpay_signature,
        )

        if not signature_valid:
            raise HTTPException(
                status_code=400,
                detail="Payment signature verification failed.",
            )

        gateway_payment = fetch_razorpay_payment(
            request.razorpay_payment_id
        )

    except PaymentGatewayError:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="Unable to verify payment with Razorpay. Please try again.",
        )

    if gateway_payment.get("id") != request.razorpay_payment_id:
        raise HTTPException(
            status_code=400,
            detail="Razorpay payment ID does not match.",
        )

    if gateway_payment.get("order_id") != payment.razorpay_order_id:
        raise HTTPException(
            status_code=400,
            detail="Payment belongs to a different Razorpay order.",
        )

    if gateway_payment.get("amount") != payment.amount_paise:
        raise HTTPException(
            status_code=400,
            detail="Payment amount does not match the order.",
        )

    if gateway_payment.get("currency") != payment.currency:
        raise HTTPException(
            status_code=400,
            detail="Payment currency does not match the order.",
        )

    gateway_status = gateway_payment.get("status")

    if gateway_status not in {"authorized", "captured"}:
        raise HTTPException(
            status_code=400,
            detail=f"Payment is not successful. Current status: {gateway_status}.",
        )

    duplicate_payment = (
        db.query(Payment)
        .filter(
            Payment.razorpay_payment_id == request.razorpay_payment_id,
            Payment.id != payment.id,
        )
        .first()
    )

    if duplicate_payment:
        raise HTTPException(
            status_code=409,
            detail="This payment has already been used.",
        )

    payment.razorpay_payment_id = request.razorpay_payment_id
    payment.signature_verified = True

    if gateway_status == "captured":
        payment.status = "PAID"
        payment.paid_at = datetime.now(timezone.utc)
    else:
        payment.status = "AUTHORIZED"

    try:
        db.commit()
        db.refresh(payment)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save payment verification.",
        )

    return {
        "message": (
            "Payment captured successfully."
            if payment.status == "PAID"
            else "Payment authorized. Waiting for payment capture."
        ),
        "order_id": order.id,
        "payment_status": payment.status,
        "order_status": order.status,
    }


@router.post("/webhook")
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    # Read the exact raw body. Do not parse it before checking the signature.
    raw_body = await request.body()

    signature = request.headers.get("X-Razorpay-Signature")
    event_id = request.headers.get("X-Razorpay-Event-Id")

    if not signature or not event_id:
        raise HTTPException(
            status_code=400,
            detail="Missing Razorpay webhook signature or event ID.",
        )

    try:
        signature_valid = verify_webhook_signature(
            raw_body=raw_body,
            received_signature=signature,
        )
    except (PaymentGatewayError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Webhook signature verification is not configured correctly.",
        )

    if not signature_valid:
        raise HTTPException(
            status_code=400,
            detail="Invalid Razorpay webhook signature.",
        )

    try:
        event_data = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook JSON.",
        )

    if not isinstance(event_data, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload.",
        )

    event_type = event_data.get("event")

    if not isinstance(event_type, str):
        raise HTTPException(
            status_code=400,
            detail="Webhook event type is missing.",
        )

    # Check whether Razorpay has already delivered this event.
    existing_event = (
        db.query(PaymentWebhookEvent)
        .filter(
            PaymentWebhookEvent.provider_event_id == event_id
        )
        .first()
    )

    if existing_event:
        return {
            "status": "duplicate",
            "message": "Webhook event was already processed.",
        }

    # Save the event in the same transaction as the payment update.
    webhook_event = PaymentWebhookEvent(
        provider_event_id=event_id,
        event_type=event_type,
        payload=event_data,
        processed_at=datetime.now(timezone.utc),
    )

    db.add(webhook_event)

    # We only mark a payment PAID for a captured payment.
    # Authorized and failed events must not mark an order as paid.
    if event_type in {"payment.captured", "order.paid"}:
        payment_entity = (
            event_data
            .get("payload", {})
            .get("payment", {})
            .get("entity", {})
        )

        if not isinstance(payment_entity, dict):
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Payment information is missing from the webhook.",
            )

        razorpay_order_id = payment_entity.get("order_id")
        razorpay_payment_id = payment_entity.get("id")

        payment = (
            db.query(Payment)
            .filter(
                Payment.razorpay_order_id == razorpay_order_id,
                Payment.method == "RAZORPAY",
            )
            .with_for_update()
            .first()
        )

        # Ignore events that do not match a Twiggy Genie payment.
        if payment:
            if (
                payment_entity.get("status") != "captured"
                or payment_entity.get("captured") is not True
            ):
                db.rollback()
                raise HTTPException(
                    status_code=400,
                    detail="Webhook does not contain a captured payment.",
                )

            if (
                payment_entity.get("amount") != payment.amount_paise
                or payment_entity.get("currency") != payment.currency
            ):
                db.rollback()
                raise HTTPException(
                    status_code=400,
                    detail="Webhook payment amount or currency does not match.",
                )

            existing_payment = (
                db.query(Payment)
                .filter(
                    Payment.razorpay_payment_id == razorpay_payment_id,
                    Payment.id != payment.id,
                )
                .first()
            )

            if existing_payment:
                db.rollback()
                raise HTTPException(
                    status_code=409,
                    detail="This Razorpay payment ID is already used.",
                )

            if payment.status != "PAID":
                payment.razorpay_payment_id = razorpay_payment_id
                payment.status = "PAID"
                payment.signature_verified = True
                payment.paid_at = datetime.now(timezone.utc)

            elif payment.razorpay_payment_id != razorpay_payment_id:
                db.rollback()
                raise HTTPException(
                    status_code=409,
                    detail="A different payment is already recorded for this order.",
                )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        # Another simultaneous delivery may have saved this event first.
        duplicate = (
            db.query(PaymentWebhookEvent)
            .filter(
                PaymentWebhookEvent.provider_event_id == event_id
            )
            .first()
        )

        if duplicate:
            return {
                "status": "duplicate",
                "message": "Webhook event was already processed.",
            }

        raise HTTPException(
            status_code=500,
            detail="Could not save webhook event.",
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not process Razorpay webhook.",
        )

    return {
        "status": "processed",
        "event": event_type,
        "message": "Webhook received successfully.",
    }