
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.delivery_auth import get_current_delivery_partner
from app.models.models import (
    DeliveryAssignment,
    DeliveryPartner,
    DeliveryEarning,
    Order,
    User,
    Payment,
    Offer,
    OfferRedemption,
)

router = APIRouter(
    prefix="/api/delivery",
    tags=["Delivery Partner Orders"],
)

def redeem_delivery_offer(db: Session, order: Order):
    """
    Redeem a reserved offer after successful order delivery.
    """

    if not order.offer_id:
        return

    redemption = (
        db.query(OfferRedemption)
        .filter(
            OfferRedemption.offer_id == order.offer_id,
            OfferRedemption.order_id == order.id,
        )
        .with_for_update()
        .first()
    )

    if not redemption or redemption.status != "RESERVED":
        return

    offer = (
        db.query(Offer)
        .filter(Offer.id == order.offer_id)
        .with_for_update()
        .first()
    )

    if not offer:
        raise HTTPException(
            status_code=500,
            detail="Offer record not found.",
        )

    # Release reserved platform budget.
    if offer.platform_budget is not None:
        offer.platform_reserved = max(
            0,
            (offer.platform_reserved or 0)
            - (redemption.platform_contribution or 0),
        )

    # Record platform spending.
    offer.platform_spent = (
        (offer.platform_spent or 0)
        + (redemption.platform_contribution or 0)
    )

    redemption.status = "REDEEMED"
    redemption.redeemed_at = datetime.now(timezone.utc)

def ensure_order_payment_allows_processing(
    order_id: str,
    db: Session,
):
    """
    Allow delivery only when:
    - COD payment is still PENDING.
    - Razorpay payment is PAID.
    """
    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .first()
    )

    if not payment:
        raise HTTPException(
            status_code=409,
            detail="Payment record not found. Delivery is blocked.",
        )

    if payment.method == "COD":
        if payment.status != "PENDING":
            raise HTTPException(
                status_code=409,
                detail="COD payment has an unexpected status.",
            )
        return

    if payment.method == "RAZORPAY":
        if payment.status != "PAID":
            raise HTTPException(
                status_code=409,
                detail="Online payment is not completed. Delivery is blocked.",
            )
        return

    raise HTTPException(
        status_code=409,
        detail="Unsupported payment method.",
    )


def order_response(order, assignment=None, request_type="ACTIVE", db=None):
    restaurant = order.restaurant

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .first()
    ) if db else None

    # Show customer contact details only to the assigned delivery partner.
    customer = None

    if db and request_type == "ACTIVE" and assignment:
        customer = (
            db.query(User)
            .filter(User.id == order.user_id)
            .first()
        )

    return {
        "assignment_id": assignment.id if assignment else None,
        "order_id": order.id,
        "assignment_status": (
            "OPEN" if request_type == "OPEN" else assignment.status
        ) if assignment else "OPEN",
        "order_status": order.status,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "assigned_at": assignment.assigned_at if assignment else None,
        "request_type": request_type,
        "restaurant_id": order.restaurant_id,

        # Customer details
        "customer_name": customer.full_name if customer else None,
        "customer_phone": customer.phone if customer else None,

        # Restaurant details
        "restaurant_name": restaurant.name if restaurant else None,
        "restaurant_city": restaurant.city if restaurant else None,
        "restaurant_lat": restaurant.lat if restaurant else None,
        "restaurant_lng": restaurant.lng if restaurant else None,

        # Payment details
        "payment_method": payment.method if payment else None,
        "payment_status": payment.status if payment else None,

        # Delivery pricing
        "delivery_distance_km": order.delivery_distance_km,
        "delivery_fee": order.delivery_fee,
        "peak_fee": order.peak_fee,
        "surge_fee": order.surge_fee,
    }

@router.get("/orders")
def get_my_delivery_orders(
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not partner.is_active:
        raise HTTPException(
            status_code=403,
            detail="Partner account is inactive",
        )

    active_assignments = (
        db.query(DeliveryAssignment)
        .options(
            joinedload(DeliveryAssignment.order).joinedload(Order.restaurant)
        )
        .filter(
            DeliveryAssignment.partner_id == partner.id,
            DeliveryAssignment.status.in_(
                ["ACCEPTED", "PICKED_UP", "DELIVERED"]
            ),
        )
        .order_by(DeliveryAssignment.assigned_at.desc())
        .all()
    )

    active_orders = [
        order_response(a.order, a, "ACTIVE", db)
        for a in active_assignments
        if a.order
    ]

    open_orders = []

    if partner.is_available:
        rows = (
            db.query(Order, DeliveryAssignment)
            .options(joinedload(Order.restaurant))
            .join(Payment, Payment.order_id == Order.id)
            .outerjoin(
                DeliveryAssignment,
                DeliveryAssignment.order_id == Order.id,
            )
            .filter(
                Order.status == "READY_FOR_PICKUP",
                Order.restaurant_id.isnot(None),
                Order.user_id.isnot(None),
                Order.delivery_address["city"].as_string().ilike(
                    partner.city
                ),
                or_(
                    DeliveryAssignment.id.is_(None),
                    DeliveryAssignment.status == "ASSIGNED",
                ),
                or_(
                    (
                        (Payment.method == "COD")
                        & (Payment.status == "PENDING")
                    ),
                    (
                        (Payment.method == "RAZORPAY")
                        & (Payment.status == "PAID")
                    ),
                ),
            )
            .order_by(Order.created_at.asc())
            .all()
        )

        open_orders = [
            order_response(order, assignment, "OPEN", db)
            for order, assignment in rows
        ]

    return {
        "partner_id": partner.id,
        "is_available": partner.is_available,
        "total": len(active_orders) + len(open_orders),
        "open_requests": open_orders,
        "active_orders": active_orders,
        "orders": open_orders + active_orders,
    }


@router.post("/orders/{order_id}/accept")
def accept_delivery(
    order_id: str,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not partner.is_active:
        raise HTTPException(
            status_code=403,
            detail="Partner account is inactive",
        )

    if not partner.is_available:
        raise HTTPException(
            status_code=400,
            detail="You are currently unavailable for deliveries",
        )

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    ensure_order_payment_allows_processing(order.id, db)

    if order.status != "READY_FOR_PICKUP":
        raise HTTPException(
            status_code=400,
            detail="This order is not available for delivery",
        )

    address_city = (order.delivery_address or {}).get("city", "")

    if address_city.strip().lower() != partner.city.strip().lower():
        raise HTTPException(
            status_code=403,
            detail="This order is outside your delivery city",
        )

    assignment = (
        db.query(DeliveryAssignment)
        .filter(DeliveryAssignment.order_id == order_id)
        .with_for_update()
        .first()
    )

    if assignment and assignment.status != "ASSIGNED":
        raise HTTPException(
            status_code=409,
            detail="Another delivery partner has already accepted this order",
        )

    now = datetime.now(timezone.utc)

    if assignment:
        assignment.partner_id = partner.id
        assignment.status = "ACCEPTED"
        assignment.assigned_at = now
    else:
        assignment = DeliveryAssignment(
            order_id=order.id,
            partner_id=partner.id,
            status="ACCEPTED",
            assigned_at=now,
        )
        db.add(assignment)

    partner.is_available = False

    try:
        db.commit()
        db.refresh(assignment)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                "This order was accepted by another partner. "
                "Refresh your requests."
            ),
        )

    return {
        "message": "Delivery accepted successfully",
        "order_id": order.id,
        "assignment_id": assignment.id,
        "assignment_status": assignment.status,
        "order_status": order.status,
    }


@router.post("/orders/{order_id}/pickup")
def pickup_order(
    order_id: str,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.order_id == order_id,
            DeliveryAssignment.partner_id == partner.id,
        )
        .first()
    )

    if not assignment:
        raise HTTPException(
            status_code=404,
            detail="Delivery assignment not found",
        )

    if assignment.status != "ACCEPTED":
        raise HTTPException(
            status_code=400,
            detail="Accept the delivery before picking up the order",
        )

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    ensure_order_payment_allows_processing(order.id, db)

    if order.status != "READY_FOR_PICKUP":
        raise HTTPException(
            status_code=400,
            detail=(
                "Restaurant must mark the order READY_FOR_PICKUP "
                "before collection"
            ),
        )

    assignment.status = "PICKED_UP"
    assignment.picked_up_at = datetime.now(timezone.utc)
    order.status = "OUT_FOR_DELIVERY"

    db.commit()

    return {
        "message": "Order picked up successfully",
        "order_id": order.id,
        "order_status": order.status,
        "assignment_status": assignment.status,
    }


@router.post("/orders/{order_id}/cash-collected")
def collect_cod_payment(
    order_id: str,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not partner.is_active:
        raise HTTPException(
            status_code=403,
            detail="Partner account is inactive",
        )

    assignment = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.order_id == order_id,
            DeliveryAssignment.partner_id == partner.id,
        )
        .with_for_update()
        .first()
    )

    if not assignment:
        raise HTTPException(
            status_code=404,
            detail="Delivery assignment not found",
        )

    if assignment.status != "PICKED_UP":
        raise HTTPException(
            status_code=400,
            detail="Only picked-up orders can collect COD payment",
        )

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    if order.status != "OUT_FOR_DELIVERY":
        raise HTTPException(
            status_code=400,
            detail="Order is not out for delivery",
        )

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .with_for_update()
        .first()
    )

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment record not found",
        )

    if payment.method != "COD":
        raise HTTPException(
            status_code=400,
            detail="This order does not use Cash on Delivery",
        )

    if payment.status == "PAID":
        return {
            "message": "COD payment has already been collected",
            "order_id": order.id,
            "payment_status": payment.status,
            "amount": order.total,
        }

    if payment.status != "PENDING":
        raise HTTPException(
            status_code=409,
            detail="COD payment cannot be collected in its current status",
        )

    payment.status = "PAID"
    payment.provider = "COD"
    payment.paid_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(payment)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to record COD payment",
        )

    return {
        "message": "Cash collected successfully",
        "order_id": order.id,
        "payment_method": payment.method,
        "payment_status": payment.status,
        "amount": order.total,
        "currency": payment.currency,
    }


@router.post("/orders/{order_id}/deliver")
def deliver_order(
    order_id: str,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.order_id == order_id,
            DeliveryAssignment.partner_id == partner.id,
        )
        .with_for_update()
        .first()
    )

    if not assignment:
        raise HTTPException(
            status_code=404,
            detail="Delivery assignment not found",
        )

    if assignment.status != "PICKED_UP":
        raise HTTPException(
            status_code=400,
            detail="Only picked-up orders can be marked as delivered",
        )

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    if order.status != "OUT_FOR_DELIVERY":
        raise HTTPException(
            status_code=400,
            detail="Order is not out for delivery",
        )

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .with_for_update()
        .first()
    )

    if not payment:
        raise HTTPException(
            status_code=409,
            detail="Payment record not found.",
        )

    if payment.method == "COD":
        if payment.status != "PAID":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Collect and record the COD payment "
                    "before completing delivery."
                ),
            )

    elif payment.method == "RAZORPAY":
        if payment.status != "PAID":
            raise HTTPException(
                status_code=409,
                detail="Online payment is not completed.",
            )

    else:
        raise HTTPException(
            status_code=409,
            detail="Unsupported payment method.",
        )

    # Use the distance saved during order confirmation.
    distance_km = float(order.delivery_distance_km or 0.0)

    # Earnings calculation (all amounts are in paise).
    base_pay_paise = 2000  # ₹20
    distance_pay_paise = int(distance_km * 800)  # ₹8 per km

    # Use the exact peak and surge fees charged to the customer.
    # Order fees are in rupees; partner earnings are in paise.
    peak_bonus_paise = int(order.peak_fee * 100)
    surge_bonus_paise = int(order.surge_fee * 100)

    incentive_paise = 0
    tip_paise = 0

    total_earnings_paise = (
        base_pay_paise
        + distance_pay_paise
        + peak_bonus_paise
        + surge_bonus_paise
        + incentive_paise
        + tip_paise
    )

    # Prevent duplicate earnings for the same assignment.
    existing_earning = (
        db.query(DeliveryEarning)
        .filter(DeliveryEarning.assignment_id == assignment.id)
        .first()
    )

    if not existing_earning:
        earning = DeliveryEarning(
            assignment_id=assignment.id,
            order_id=order.id,
            partner_id=partner.id,
            distance_km=distance_km,
            base_pay_paise=base_pay_paise,
            distance_pay_paise=distance_pay_paise,
            peak_bonus_paise=peak_bonus_paise,
            surge_bonus_paise=surge_bonus_paise,
            incentive_paise=incentive_paise,
            tip_paise=tip_paise,
            total_earnings_paise=total_earnings_paise,
            payout_status="PENDING",
        )
        db.add(earning)

    # ==========================================
    # REDEEM RESERVED OFFER
    # ==========================================

    redeem_delivery_offer(db, order)

    # ==========================================
    # COMPLETE DELIVERY
    # ==========================================

    assignment.status = "DELIVERED"
    assignment.delivered_at = datetime.now(timezone.utc)

    order.status = "DELIVERED"

    partner.is_available = True

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to complete delivery and save partner earnings.",
        )

    return {
        "message": "Order delivered successfully",
        "order_id": order.id,
        "order_status": order.status,
        "assignment_status": assignment.status,
        "delivery_earnings": {
            "base_pay": base_pay_paise / 100,
            "distance_pay": distance_pay_paise / 100,
            "peak_bonus": peak_bonus_paise / 100,
            "surge_bonus": surge_bonus_paise / 100,
            "incentive": incentive_paise / 100,
            "tip": tip_paise / 100,
            "total": total_earnings_paise / 100,
        },
    }


@router.put("/availability")
def update_delivery_availability(
    is_available: bool,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not is_available:
        active = (
            db.query(DeliveryAssignment)
            .filter(
                DeliveryAssignment.partner_id == partner.id,
                DeliveryAssignment.status.in_(
                    ["ACCEPTED", "PICKED_UP"]
                ),
            )
            .first()
        )

        if active:
            raise HTTPException(
                status_code=400,
                detail="Complete your active delivery before going offline",
            )

    partner.is_available = is_available
    db.commit()

    return {
        "message": "Availability updated successfully",
        "partner_id": partner.id,
        "is_available": partner.is_available,
    }


@router.get("/earnings")
def get_delivery_earnings(
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    earnings = (
        db.query(DeliveryEarning)
        .filter(DeliveryEarning.partner_id == partner.id)
        .order_by(DeliveryEarning.created_at.desc())
        .all()
    )

    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))

    today_start = now_ist.replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    week_start = today_start - timedelta(days=today_start.weekday())

    today_start_utc = today_start.astimezone(timezone.utc)
    week_start_utc = week_start.astimezone(timezone.utc)

    today_earnings = [
        item for item in earnings
        if item.created_at >= today_start_utc
    ]

    weekly_earnings = [
        item for item in earnings
        if item.created_at >= week_start_utc
    ]

    total_paise = sum(
        item.total_earnings_paise for item in earnings
    )

    pending_paise = sum(
        item.total_earnings_paise
        for item in earnings
        if item.payout_status == "PENDING"
    )

    paid_paise = sum(
        item.total_earnings_paise
        for item in earnings
        if item.payout_status == "PAID"
    )

    today_paise = sum(
        item.total_earnings_paise for item in today_earnings
    )

    weekly_paise = sum(
        item.total_earnings_paise for item in weekly_earnings
    )

    return {
        "total_earnings": total_paise / 100,
        "pending_earnings": pending_paise / 100,
        "paid_earnings": paid_paise / 100,

        "today_earnings": today_paise / 100,
        "weekly_earnings": weekly_paise / 100,

        "today_deliveries": len(today_earnings),
        "weekly_deliveries": len(weekly_earnings),

        "completed_deliveries": len(earnings),

        "earnings": [
            {
                "order_id": item.order_id,
                "distance_km": item.distance_km,
                "base_pay": item.base_pay_paise / 100,
                "distance_pay": item.distance_pay_paise / 100,
                "peak_bonus": item.peak_bonus_paise / 100,
                "surge_bonus": item.surge_bonus_paise / 100,
                "incentive": item.incentive_paise / 100,
                "tip": item.tip_paise / 100,
                "total": item.total_earnings_paise / 100,
                "payout_status": item.payout_status,
                "created_at": item.created_at,
            }
            for item in earnings
        ],
    }
