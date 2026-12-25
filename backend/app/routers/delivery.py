
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.delivery_auth import get_current_delivery_partner
from app.models.models import (
    DeliveryAssignment,
    DeliveryPartner,
    Order,
)

router = APIRouter(
    prefix="/api/delivery",
    tags=["Delivery Partner Orders"],
)


def order_response(order, assignment=None, request_type="ACTIVE"):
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
    }


@router.get("/orders")
def get_my_delivery_orders(
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not partner.is_active:
        raise HTTPException(status_code=403, detail="Partner account is inactive")

    # Orders already accepted or being delivered by this partner.
    active_assignments = (
        db.query(DeliveryAssignment)
        .options(joinedload(DeliveryAssignment.order))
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
        order_response(a.order, a, "ACTIVE")
        for a in active_assignments
        if a.order
    ]

    # Open requests are visible to all online partners in the same city.
    open_orders = []

    if partner.is_available:
        rows = (
            db.query(Order, DeliveryAssignment)
            .outerjoin(
                DeliveryAssignment,
                DeliveryAssignment.order_id == Order.id,
            )
            .filter(
                Order.status == "READY_FOR_PICKUP",
                Order.restaurant_id.isnot(None),
                Order.user_id.isnot(None),
                # Match orders in the partner's city through the delivery address.
                Order.delivery_address["city"].as_string().ilike(partner.city),
                or_(
                    DeliveryAssignment.id.is_(None),
                    DeliveryAssignment.status == "ASSIGNED",
                ),
            )
            .order_by(Order.created_at.asc())
            .all()
        )

        open_orders = [
            order_response(order, assignment, "OPEN")
            for order, assignment in rows
        ]

    return {
        "partner_id": partner.id,
        "is_available": partner.is_available,
        "total": len(active_orders) + len(open_orders),
        "open_requests": open_orders,
        "active_orders": active_orders,
        # Combined list retained for compatibility with the existing dashboard.
        "orders": open_orders + active_orders,
    }


@router.post("/orders/{order_id}/accept")
def accept_delivery(
    order_id: str,
    partner: DeliveryPartner = Depends(get_current_delivery_partner),
    db: Session = Depends(get_db),
):
    if not partner.is_active:
        raise HTTPException(status_code=403, detail="Partner account is inactive")

    if not partner.is_available:
        raise HTTPException(
            status_code=400,
            detail="You are currently unavailable for deliveries",
        )

    # Lock the order row. Concurrent partners must wait for the first
    # acceptance to finish before attempting to claim the same order.
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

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
        # Claim an older automatically assigned request.
        assignment.partner_id = partner.id
        assignment.status = "ACCEPTED"
        assignment.assigned_at = now
    else:
        # New flow: create the assignment only after acceptance.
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
            detail="This order was accepted by another partner. Refresh your requests.",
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
        raise HTTPException(status_code=404, detail="Delivery assignment not found")

    if assignment.status != "ACCEPTED":
        raise HTTPException(
            status_code=400,
            detail="Accept the delivery before picking up the order",
        )

    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status != "READY_FOR_PICKUP":
        raise HTTPException(
            status_code=400,
            detail="Restaurant must mark the order READY_FOR_PICKUP before collection",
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
        raise HTTPException(status_code=404, detail="Delivery assignment not found")

    if assignment.status != "PICKED_UP":
        raise HTTPException(
            status_code=400,
            detail="Only picked-up orders can be marked as delivered",
        )

    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status != "OUT_FOR_DELIVERY":
        raise HTTPException(
            status_code=400,
            detail="Order is not out for delivery",
        )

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
    # Do not allow a partner to go offline while holding an active delivery.
    if not is_available:
        active = (
            db.query(DeliveryAssignment)
            .filter(
                DeliveryAssignment.partner_id == partner.id,
                DeliveryAssignment.status.in_(["ACCEPTED", "PICKED_UP"]),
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
