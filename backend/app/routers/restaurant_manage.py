from uuid import uuid4
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pathlib import Path
from io import BytesIO

from fastapi import UploadFile, File
from PIL import Image, UnidentifiedImageError

from app.database import get_db
from app.models.models import (
    Restaurant,
    Dish,
    Order,
    OrderItem,
    Payment,
    DeliveryPartner,
    DeliveryAssignment,
    Offer,
    RestaurantOfferParticipation
)
from app.restaurant_auth import get_current_restaurant_account


class DishCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=2000)
    image_url: str | None = Field(default=None, max_length=1000)
    veg_type: str = Field(default="veg", pattern="^(veg|nonveg)$")
    jain_friendly: bool = False
    spice_level: int = Field(default=1, ge=0, le=5)
    allergens: list[str] = Field(default_factory=list)
    price: int = Field(gt=0, le=100000)
    prep_minutes: int = Field(default=15, ge=1, le=300)


class DishUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = Field(default=None, max_length=1000)
    veg_type: str | None = Field(default=None, pattern="^(veg|nonveg)$")
    jain_friendly: bool | None = None
    spice_level: int | None = Field(default=None, ge=0, le=5)
    allergens: list[str] | None = None
    price: int | None = Field(default=None, gt=0, le=100000)
    prep_minutes: int | None = Field(default=None, ge=1, le=300)


class DishAvailabilityRequest(BaseModel):
    is_available: bool

class OfferParticipationRequest(BaseModel):
    status: str = Field(pattern="^(ACCEPTED|DECLINED)$")
    
router = APIRouter(
    prefix="/api/restaurant/manage",
    tags=["Restaurant Management"]
)

def ensure_order_payment_allows_processing(
    order_id: str,
    db: Session
):
    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .first()
    )

    if not payment:
        raise HTTPException(
            status_code=409,
            detail="Payment record not found. Order processing is blocked."
        )

    # COD orders can proceed because payment is collected on delivery.
    if payment.method == "COD":
        if payment.status != "PENDING":
            raise HTTPException(
                status_code=409,
                detail="COD order has an unexpected payment status."
            )
        return

    # Online orders must be successfully captured.
    if payment.method == "RAZORPAY" and payment.status != "PAID":
        raise HTTPException(
            status_code=409,
            detail="Online payment is not completed. Order processing is blocked."
        )

    if payment.method not in {"COD", "RAZORPAY"}:
        raise HTTPException(
            status_code=409,
            detail="Unsupported payment method."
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
            "commission_rate": order.commission_rate,
            "commission_amount": order.commission_amount,
            "restaurant_earning": order.restaurant_earning,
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
    ensure_order_payment_allows_processing(order.id, db)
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
    ensure_order_payment_allows_processing(order.id, db)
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
    ensure_order_payment_allows_processing(order.id, db)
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
    ensure_order_payment_allows_processing(order.id, db)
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
    

# Get restaurant menu
@router.get("/menu")
def get_restaurant_menu(
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == account.restaurant_id)
        .order_by(Dish.name.asc())
        .all()
    )

    return {
        "total_items": len(dishes),
        "items": [
            {
                "id": dish.id,
                "name": dish.name,
                "description": dish.description,
                "image_url": dish.image_url,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
                "is_available": dish.is_available
            }
            for dish in dishes
        ]
    }


# Add a new menu item
@router.post("/menu", status_code=201)
def create_menu_item(
    request: DishCreateRequest,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    dish = Dish(
        id=str(uuid4())[:12],
        restaurant_id=account.restaurant_id,
        name=request.name.strip(),
        description=request.description.strip(),
        image_url=request.image_url,
        veg_type=request.veg_type,
        jain_friendly=request.jain_friendly,
        spice_level=request.spice_level,
        allergens=request.allergens,
        price=request.price,
        prep_minutes=request.prep_minutes,
        rating=0.0,
        is_available=True
    )

    db.add(dish)
    db.commit()
    db.refresh(dish)

    return {
        "message": "Menu item added successfully",
        "item": {
            "id": dish.id,
            "name": dish.name,
            "price": dish.price,
            "is_available": dish.is_available
        }
    }


# Update an existing menu item
@router.put("/menu/{dish_id}")
def update_menu_item(
    dish_id: str,
    request: DishUpdateRequest,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    dish = db.query(Dish).filter(
        Dish.id == dish_id,
        Dish.restaurant_id == account.restaurant_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Menu item not found"
        )

    updates = request.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(dish, field, value)

    db.commit()
    db.refresh(dish)

    return {
        "message": "Menu item updated successfully",
        "id": dish.id,
        "name": dish.name,
        "price": dish.price
    }


# Delete a menu item
@router.delete("/menu/{dish_id}")
def delete_menu_item(
    dish_id: str,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    dish = db.query(Dish).filter(
        Dish.id == dish_id,
        Dish.restaurant_id == account.restaurant_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Menu item not found"
        )

    # Protect existing order history.
    order_item_exists = db.query(OrderItem).filter(
        OrderItem.dish_id == dish.id
    ).first()

    if order_item_exists:
        raise HTTPException(
            status_code=409,
            detail="This dish is part of order history. Mark it unavailable instead of deleting it."
        )

    db.delete(dish)
    db.commit()

    return {
        "message": "Menu item deleted successfully",
        "dish_id": dish_id
    }


# Change menu item availability
@router.patch("/menu/{dish_id}/availability")
def update_menu_item_availability(
    dish_id: str,
    request: DishAvailabilityRequest,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    dish = db.query(Dish).filter(
        Dish.id == dish_id,
        Dish.restaurant_id == account.restaurant_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Menu item not found"
        )

    dish.is_available = request.is_available

    db.commit()
    db.refresh(dish)

    return {
        "message": "Menu item availability updated",
        "dish_id": dish.id,
        "is_available": dish.is_available
    }

@router.post("/menu/{dish_id}/image")
async def upload_dish_image(
    dish_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    account=Depends(get_current_restaurant_account),
):
    # Check dish ownership
    dish = db.query(Dish).filter(
        Dish.id == dish_id,
        Dish.restaurant_id == account.restaurant_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Dish not found."
        )

    # Maximum upload size: 5 MB
    contents = await file.read(5 * 1024 * 1024 + 1)

    if not contents or len(contents) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Image must be smaller than 5 MB."
        )

    try:
        image = Image.open(BytesIO(contents))

        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise HTTPException(
                status_code=400,
                detail="Only JPG, PNG and WEBP images are allowed."
            )

        image.verify()

        image = Image.open(BytesIO(contents))

        if image.width > 6000 or image.height > 6000:
            raise HTTPException(
                status_code=400,
                detail="Image dimensions must not exceed 6000 × 6000."
            )

        image_format = image.format

        # Re-encode image using a safe generated filename
        filename = f"{uuid4().hex}.{image_format.lower()}"

        upload_dir = Path(__file__).resolve().parents[2] / "uploads" / "dishes"
        upload_dir.mkdir(parents=True, exist_ok=True)

        image_path = upload_dir / filename

        if image_format == "JPEG":
            image.convert("RGB").save(image_path, format="JPEG", quality=90)
        else:
            image.save(image_path, format=image_format)

    except UnidentifiedImageError:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is not a valid image."
        )

    dish.image_url = f"/uploads/dishes/{filename}"
    db.commit()
    db.refresh(dish)

    return {
        "message": "Dish image uploaded successfully.",
        "dish_id": dish.id,
        "image_url": dish.image_url
    }
    

# ==========================================
# RESTAURANT OFFER PARTICIPATION
# ==========================================

# View offers available to this restaurant
@router.get("/offers")
def get_restaurant_offers(
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    now = datetime.now(timezone.utc)

    offers = (
        db.query(Offer)
        .filter(
            Offer.is_active.is_(True),
            Offer.end_at >= now,
            (
                (Offer.restaurant_id == None) |
                (Offer.restaurant_id == account.restaurant_id)
            )
        )
        .order_by(Offer.created_at.desc())
        .all()
    )

    result = []

    for offer in offers:
        participation = (
            db.query(RestaurantOfferParticipation)
            .filter(
                RestaurantOfferParticipation.offer_id == offer.id,
                RestaurantOfferParticipation.restaurant_id == account.restaurant_id
            )
            .first()
        )

        result.append({
            "offer_id": offer.id,
            "title": offer.title,
            "description": offer.description,
            "offer_category": offer.offer_category,
            "target": offer.target,
            "trigger_type": offer.trigger_type,
            "code": offer.code,
            "discount_type": offer.discount_type,
            "discount_value": offer.discount_value,
            "max_discount": offer.max_discount,
            "min_order_value": offer.min_order_value,
            "start_at": offer.start_at.isoformat() if offer.start_at else None,
            "end_at": offer.end_at.isoformat() if offer.end_at else None,
            "offer_type": offer.offer_type,
            "platform_funding_percent": offer.platform_funding_percent,
            "restaurant_funding_percent": offer.restaurant_funding_percent,
            "restaurant_participation_required": offer.restaurant_participation_required,
            "participation_status": (
                participation.status if participation else "NOT_RESPONDED"
            ),
        })

    return {
        "restaurant_id": account.restaurant_id,
        "total_offers": len(result),
        "offers": result
    }


# Accept or decline an offer
@router.post("/offers/{offer_id}/participation")
def update_restaurant_offer_participation(
    offer_id: str,
    request: OfferParticipationRequest,
    account=Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    # Lock offer to prevent concurrent participation updates.
    offer = (
        db.query(Offer)
        .filter(Offer.id == offer_id)
        .with_for_update()
        .first()
    )

    if not offer:
        raise HTTPException(
            status_code=404,
            detail="Offer not found"
        )

    if not offer.is_active:
        raise HTTPException(
            status_code=400,
            detail="This offer is not active"
        )

    now = datetime.now(timezone.utc)

    if offer.end_at and offer.end_at < now:
        raise HTTPException(
            status_code=400,
            detail="This offer has expired"
        )

    # Restaurant-specific offers cannot be accessed by other restaurants.
    if (
        offer.restaurant_id is not None
        and offer.restaurant_id != account.restaurant_id
    ):
        raise HTTPException(
            status_code=403,
            detail="This offer is not available to your restaurant"
        )

    # Only shared-funded offers require participation.
    if (
        not offer.restaurant_participation_required
        or offer.restaurant_funding_percent <= 0
    ):
        raise HTTPException(
            status_code=400,
            detail="This offer does not require restaurant participation"
        )

    participation = (
        db.query(RestaurantOfferParticipation)
        .filter(
            RestaurantOfferParticipation.offer_id == offer.id,
            RestaurantOfferParticipation.restaurant_id == account.restaurant_id
        )
        .with_for_update()
        .first()
    )

    if not participation:
        participation = RestaurantOfferParticipation(
            offer_id=offer.id,
            restaurant_id=account.restaurant_id,
            status=request.status
        )
        db.add(participation)

    else:
        participation.status = request.status

    if request.status == "ACCEPTED":
        participation.accepted_at = now
        participation.declined_at = None
    else:
        participation.declined_at = now
        participation.accepted_at = None

    try:
        db.commit()
        db.refresh(participation)
    except Exception:
        db.rollback()
        raise

    return {
        "message": (
            "Offer accepted successfully"
            if request.status == "ACCEPTED"
            else "Offer declined successfully"
        ),
        "offer_id": offer.id,
        "restaurant_id": account.restaurant_id,
        "participation_status": participation.status
    }
