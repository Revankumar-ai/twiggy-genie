
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

import math
from zoneinfo import ZoneInfo


from app.database import get_db
from app.delivery_auth import get_current_delivery_partner
from app.models.models import (
    DeliveryAssignment,
    DeliveryPartner,
    DeliveryEarning,
    Order,
    Payment,
    Restaurant,
)

router = APIRouter(
    prefix="/api/delivery",
    tags=["Delivery Partner Orders"],
)

def calculate_distance_km(restaurant, delivery_address):
    """
    Calculate the straight-line distance between the restaurant
    and the customer's saved map location.
    """

    if not restaurant or not delivery_address:
        return 0.0

    try:
        restaurant_lat = float(restaurant.lat)
        restaurant_lng = float(restaurant.lng)

        customer_lat = float(delivery_address.get("latitude"))
        customer_lng = float(delivery_address.get("longitude"))

        earth_radius_km = 6371.0

        lat_difference = math.radians(customer_lat - restaurant_lat)
        lng_difference = math.radians(customer_lng - restaurant_lng)

        a = (
            math.sin(lat_difference / 2) ** 2
            + math.cos(math.radians(restaurant_lat))
            * math.cos(math.radians(customer_lat))
            * math.sin(lng_difference / 2) ** 2
        )

        distance = 2 * earth_radius_km * math.asin(math.sqrt(a))

        return round(distance, 2)

    except (TypeError, ValueError):
        return 0.0


def calculate_peak_bonus_paise():
    """Return ₹10 during peak food-ordering hours in India."""

    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    current_time = now.hour * 60 + now.minute

    lunch_peak = 12 * 60 <= current_time < 15 * 60
    dinner_peak = 19 * 60 <= current_time < 22 * 60

    return 1000 if lunch_peak or dinner_peak else 0

def calculate_surge_bonus_paise(ready_orders, available_partners):
    """
    Calculate surge bonus based on demand and available delivery partners.
    Maximum surge bonus: ₹30.
    """

    if available_partners <= 0:
        return 3000  # ₹30

    demand_ratio = ready_orders / available_partners

    if demand_ratio <= 1:
        return 0

    bonus_rupees = min(30, (demand_ratio - 1) * 10)

    return int(bonus_rupees * 100)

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

        # Restaurant details
        "restaurant_name": restaurant.name if restaurant else None,
        "restaurant_city": restaurant.city if restaurant else None,
        "restaurant_lat": restaurant.lat if restaurant else None,
        "restaurant_lng": restaurant.lng if restaurant else None,
        
        # Payment details
        "payment_method": payment.method if payment else None,
        "payment_status": payment.status if payment else None,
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

    # Orders already accepted or being delivered by this partner.
    active_assignments = (
        db.query(DeliveryAssignment)
        .options(joinedload(DeliveryAssignment.order).joinedload(Order.restaurant))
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

    # Open requests are visible only when payment rules allow delivery.
    open_orders = []

    if partner.is_available:
        rows = (
            db.query(Order, DeliveryAssignment).options(joinedload(Order.restaurant))
            .join(
                Payment,
                Payment.order_id == Order.id,
            )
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
            order_response(order, assignment, "OPEN" ,db)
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

    # Lock the order to prevent multiple partners accepting it.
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

    # Verify that this order belongs to this delivery partner.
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

    # Lock the order.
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

    # Lock the payment record.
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

    # Allow safe retries if payment was already collected.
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

    # Record that cash was collected.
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

    # COD remains PENDING until cash is collected.
    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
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
                detail="Collect and record the COD payment before completing delivery.",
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
    
    # Get restaurant location
    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.id == order.restaurant_id)
        .first()
    )

    # Calculate delivery distance
    distance_km = calculate_distance_km(
        restaurant,
        order.delivery_address
    )

    # Earnings calculation (all amounts are in paise)
    base_pay_paise = 2000  # ₹20
    distance_pay_paise = int(distance_km * 800)  # ₹8 per km
    peak_bonus_paise = calculate_peak_bonus_paise()

    # Count orders waiting for delivery
    ready_orders = (
        db.query(Order)
        .filter(Order.status == "READY_FOR_PICKUP")
        .count()
    )

    # Count available delivery partners
    available_partners = (
        db.query(DeliveryPartner)
        .filter(
            DeliveryPartner.is_active == True,
            DeliveryPartner.is_available == True,
        )
        .count()
    )

    surge_bonus_paise = calculate_surge_bonus_paise(
        ready_orders,
        available_partners
    )

    # Incentives and tips will be added in later steps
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

    # Prevent duplicate earnings for the same assignment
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
    
    
    assignment.status = "DELIVERED"
    assignment.delivered_at = datetime.now(timezone.utc)
    order.status = "DELIVERED"

    partner.is_available = True

    db.commit()

    return {
        "message": "Order delivered successfully",
        "order_id": order.id,
        "order_status": order.status,
        "assignment_status": assignment.status,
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
    # Get all earnings for this delivery partner
    earnings = (
        db.query(DeliveryEarning)
        .filter(DeliveryEarning.partner_id == partner.id)
        .order_by(DeliveryEarning.created_at.desc())
        .all()
    )

    # Calculate Indian local date boundaries
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))

    today_start = now_ist.replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    week_start = today_start - timedelta(days=today_start.weekday())

    # Convert boundaries to UTC for database comparison
    today_start_utc = today_start.astimezone(timezone.utc)
    week_start_utc = week_start.astimezone(timezone.utc)

    # Filter today's and this week's earnings
    today_earnings = [
        item for item in earnings
        if item.created_at >= today_start_utc
    ]

    weekly_earnings = [
        item for item in earnings
        if item.created_at >= week_start_utc
    ]

    # Calculate totals in paise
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
