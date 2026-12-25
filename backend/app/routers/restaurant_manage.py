
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import (
    Restaurant,
    Order,
    DeliveryPartner,
    DeliveryAssignment
)
from app.restaurant_auth import get_current_restaurant_account


router = APIRouter(
    prefix="/api/restaurant/manage",
    tags=["Restaurant Management"]
)


# Get restaurant profile
@router.get("/profile")
def get_restaurant_profile(
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == account.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    return {
        "restaurant_id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": restaurant.description,
        "latitude": restaurant.lat,
        "longitude": restaurant.lng,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "price_band": restaurant.price_band
    }


# Update restaurant profile
class RestaurantProfileUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=2000)
    open_hours: str | None = Field(default=None, max_length=40)
    is_open: bool | None = None


@router.put("/profile")
def update_restaurant_profile(
    request: RestaurantProfileUpdateRequest,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == account.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    updates = request.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    for field, value in updates.items():
        setattr(restaurant, field, value)

    db.commit()
    db.refresh(restaurant)

    return {
        "message": "Restaurant profile updated successfully",
        "restaurant_id": restaurant.id,
        "description": restaurant.description,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open
    }


# Get restaurant orders
@router.get("/orders")
def get_restaurant_orders(
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    orders = (
        db.query(Order)
        .filter(Order.restaurant_id == account.restaurant_id)
        .order_by(Order.created_at.desc())
        .all()
    )

    result = []

    for order in orders:
        assignment = (
            db.query(DeliveryAssignment)
            .filter(DeliveryAssignment.order_id == order.id)
            .first()
        )

        partner = assignment.partner if assignment else None

        result.append({
            "order_id": order.id,
            "status": order.status,
            "subtotal": order.subtotal,
            "delivery_fee": order.delivery_fee,
            "total": order.total,
            "delivery_address": order.delivery_address,
            "created_at": (
                order.created_at.isoformat()
                if order.created_at else None
            ),
            "delivery": {
                "assignment_id": assignment.id if assignment else None,
                "assignment_status": assignment.status if assignment else None,
                "partner_id": partner.id if partner else None,
                "partner_name": partner.full_name if partner else None
            },
            "items": [
                {
                    "dish_id": item.dish_id,
                    "dish_name": item.dish_name,
                    "unit_price": item.unit_price,
                    "quantity": item.quantity,
                    "item_total": item.unit_price * item.quantity
                }
                for item in order.items
            ]
        })

    return {
        "restaurant_id": account.restaurant_id,
        "total_orders": len(result),
        "orders": result
    }


# Accept an incoming order
@router.post("/orders/{order_id}/accept")
def accept_restaurant_order(
    order_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.restaurant_id == account.restaurant_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found for this restaurant"
        )

    if order.status != "PLACED":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot accept order with status {order.status}"
        )

    order.status = "ACCEPTED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order accepted successfully",
        "order_id": order.id,
        "status": order.status
    }


# Reject an incoming order
@router.post("/orders/{order_id}/reject")
def reject_restaurant_order(
    order_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.restaurant_id == account.restaurant_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found for this restaurant"
        )

    if order.status != "PLACED":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reject order with status {order.status}"
        )

    order.status = "REJECTED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order rejected successfully",
        "order_id": order.id,
        "status": order.status
    }


# Start preparing an accepted order
@router.post("/orders/{order_id}/prepare")
def prepare_restaurant_order(
    order_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.restaurant_id == account.restaurant_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found for this restaurant"
        )

    if order.status != "ACCEPTED":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot prepare order with status {order.status}"
        )

    order.status = "PREPARING"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order preparation started successfully",
        "order_id": order.id,
        "status": order.status
    }


# Assign an available delivery partner
@router.post("/orders/{order_id}/assign-delivery")
def assign_delivery_partner(
    order_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.restaurant_id == account.restaurant_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found for this restaurant"
        )

    if order.status != "PREPARING":
        raise HTTPException(
            status_code=400,
            detail="Only PREPARING orders can be assigned for delivery"
        )

    existing_assignment = db.query(DeliveryAssignment).filter(
        DeliveryAssignment.order_id == order.id
    ).first()

    if existing_assignment:
        raise HTTPException(
            status_code=409,
            detail="Delivery partner is already assigned to this order"
        )

    partner = (
        db.query(DeliveryPartner)
        .filter(
            DeliveryPartner.city.ilike(order.restaurant.city),
            DeliveryPartner.is_available.is_(True),
            DeliveryPartner.is_active.is_(True)
        )
        .with_for_update()
        .first()
    )

    if not partner:
        raise HTTPException(
            status_code=404,
            detail="No available delivery partner in this city"
        )

    assignment = DeliveryAssignment(
        order_id=order.id,
        partner_id=partner.id,
        status="ASSIGNED"
    )

    partner.is_available = False

    db.add(assignment)
    db.commit()
    db.refresh(assignment)

    return {
        "message": "Delivery partner assigned successfully",
        "order_id": order.id,
        "partner_id": partner.id,
        "partner_name": partner.full_name,
        "assignment_id": assignment.id,
        "assignment_status": assignment.status
    }


# Mark order ready for delivery pickup
@router.post("/orders/{order_id}/ready")
def mark_order_ready(
    order_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.restaurant_id == account.restaurant_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found for this restaurant"
        )

    if order.status != "PREPARING":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot mark order ready with status {order.status}"
        )

    order.status = "READY_FOR_PICKUP"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order is ready. Delivery partners can now accept it.",
        "order_id": order.id,
        "status": order.status
    }