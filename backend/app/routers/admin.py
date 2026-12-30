from datetime import datetime, date, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.database import get_db
from app.admin_auth import get_current_admin

from app.models.models import (
    AdminAccount,
    User,
    Restaurant,
    RestaurantAccount,
    RestaurantAccountRecoveryRequest,
    DeliveryPartner,
    Order,
    DeliveryAssignment,
    DeliveryEarning,
    Payment,
    Offer,
)


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Dashboard"]
)


# 1. Admin dashboard overview
@router.get("/overview")
def admin_overview(
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    return {
        "total_customers": db.query(User).count(),
        "total_restaurants": db.query(Restaurant).count(),
        "total_restaurant_accounts": db.query(RestaurantAccount).count(),
        "total_delivery_partners": db.query(DeliveryPartner).count(),
        "available_delivery_partners": db.query(DeliveryPartner).filter(
            DeliveryPartner.is_available.is_(True),
            DeliveryPartner.is_active.is_(True)
        ).count(),
        "total_orders": db.query(Order).count(),
        "admin": admin.full_name
    }


# 2. View all orders
# 2. View, search and filter all orders

@router.get("/orders")
def admin_orders(
    search: str = None,
    status: str = None,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    query = db.query(Order)

    # Normalize and filter order status
    if status and status.strip().upper() != "ALL":
        selected_status = status.strip().upper()

        query = query.filter(
            func.upper(func.trim(Order.status)) == selected_status
        )

    # Search by Order ID, Customer ID or Restaurant ID
    if search and search.strip():
        search_value = f"%{search.strip()}%"

        query = query.filter(
            or_(
                Order.id.ilike(search_value),
                Order.user_id.ilike(search_value),
                Order.restaurant_id.ilike(search_value)
            )
        )

    orders = query.order_by(
        Order.created_at.desc()
    ).all()

    result = []

    for order in orders:
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == order.restaurant_id
        ).first()

        assignment = db.query(DeliveryAssignment).filter(
            DeliveryAssignment.order_id == order.id
        ).first()

        partner = None

        if assignment:
            partner = db.query(DeliveryPartner).filter(
                DeliveryPartner.id == assignment.partner_id
            ).first()

        payment = db.query(Payment).filter(
            Payment.order_id == order.id
        ).first()

        result.append({
            "order_id": order.id,
            "status": order.status,
            "restaurant_id": order.restaurant_id,
            "restaurant_name": restaurant.name if restaurant else None,
            "customer_id": order.user_id,
            "subtotal": order.subtotal,
            "delivery_fee": order.delivery_fee,
            "peak_fee": order.peak_fee,
            "surge_fee": order.surge_fee,
            "delivery_distance_km": order.delivery_distance_km,
            "commission_rate": order.commission_rate,
            "commission_amount": order.commission_amount,
            "restaurant_earning": order.restaurant_earning,
            "total": order.total,
            "payment_method": payment.method if payment else None,
            "payment_status": payment.status if payment else None,
            "delivery_partner": partner.full_name if partner else None,
            "delivery_status": assignment.status if assignment else None,
            "created_at": (
                order.created_at.isoformat()
                if order.created_at else None
            )
        })

    return {
        "total_orders": len(result),
        "orders": result
    }



# 3. View all restaurants
@router.get("/restaurants")
def admin_restaurants(
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    restaurants = db.query(Restaurant).order_by(
        Restaurant.name.asc()
    ).all()

    return {
        "total_restaurants": len(restaurants),
        "restaurants": [
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band
            }
            for restaurant in restaurants
        ]
    }


# 4. View all delivery partners
@router.get("/delivery-partners")
def admin_delivery_partners(
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    partners = db.query(DeliveryPartner).order_by(
        DeliveryPartner.created_at.desc()
    ).all()

    return {
        "total_delivery_partners": len(partners),
        "delivery_partners": [
            {
                "id": partner.id,
                "full_name": partner.full_name,
                "email": partner.email,
                "phone": partner.phone,
                "city": partner.city,
                "is_available": partner.is_available,
                "is_active": partner.is_active
            }
            for partner in partners
        ]
    }


# 5. Financial overview
@router.get("/finance")
def admin_finance(
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    orders = db.query(Order).all()
    payments = db.query(Payment).all()
    earnings = db.query(DeliveryEarning).all()

    paid_payments = [
        payment for payment in payments
        if payment.status == "PAID"
    ]

    paid_delivery_earnings = [
        earning for earning in earnings
        if earning.payout_status == "PAID"
    ]

    pending_delivery_earnings = [
        earning for earning in earnings
        if earning.payout_status == "PENDING"
    ]

    return {
        "total_food_sales": round(
            sum(order.subtotal or 0 for order in orders), 2
        ),
        "total_restaurant_commission": round(
            sum(order.commission_amount or 0 for order in orders), 2
        ),
        "total_restaurant_earnings": round(
            sum(order.restaurant_earning or 0 for order in orders), 2
        ),
        "total_customer_delivery_charges": round(
            sum(
                (order.delivery_fee or 0)
                + (order.peak_fee or 0)
                + (order.surge_fee or 0)
                for order in orders
            ), 2
        ),
        "total_customer_payments_received": round(
            sum(payment.amount_paise or 0 for payment in paid_payments) / 100,
            2
        ),
        "delivery_partner_paid": round(
            sum(
                earning.total_earnings_paise or 0
                for earning in paid_delivery_earnings
            ) / 100,
            2
        ),
        "delivery_partner_pending": round(
            sum(
                earning.total_earnings_paise or 0
                for earning in pending_delivery_earnings
            ) / 100,
            2
        ),
        "currency": "INR",
        "note": (
            "These are separate collection and payout totals. "
            "They are not a calculation of net platform profit."
        )
    }


# 6. Daily and monthly order reports

# 6. Daily, weekly and monthly order reports
@router.get("/reports")
def admin_reports(
    period: str = "daily",
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    if period not in {"daily", "weekly", "monthly"}:
        raise HTTPException(
            status_code=400,
            detail="Period must be daily, weekly or monthly."
        )

    orders = db.query(Order).order_by(
        Order.created_at.desc()
    ).all()

    reports = {}

    for order in orders:
        if not order.created_at:
            continue

        if period == "daily":
            key = order.created_at.date().isoformat()

        elif period == "weekly":
            iso_calendar = order.created_at.isocalendar()
            key = f"{iso_calendar.year}-W{iso_calendar.week:02d}"

        else:
            key = order.created_at.strftime("%Y-%m")

        if key not in reports:
            reports[key] = {
                "orders": 0,
                "food_sales": 0,
                "delivery_charges": 0,
                "restaurant_commission": 0,
                "restaurant_earnings": 0,
                "customer_order_total": 0
            }

        reports[key]["orders"] += 1
        reports[key]["food_sales"] += order.subtotal or 0
        reports[key]["delivery_charges"] += (
            (order.delivery_fee or 0)
            + (order.peak_fee or 0)
            + (order.surge_fee or 0)
        )
        reports[key]["restaurant_commission"] += (
            order.commission_amount or 0
        )
        reports[key]["restaurant_earnings"] += (
            order.restaurant_earning or 0
        )
        reports[key]["customer_order_total"] += order.total or 0

    return {
        "period": period,
        "reports": reports
    }



# ===== ADMIN MANAGEMENT CONTROLS =====

class RestaurantStatusUpdate(BaseModel):
    is_open: bool


class DeliveryPartnerStatusUpdate(BaseModel):
    is_active: bool


class AdminOrderStatusUpdate(BaseModel):
    status: str


# 7. Open or close a restaurant
@router.patch("/restaurants/{restaurant_id}/status")
def update_restaurant_status(
    restaurant_id: str,
    data: RestaurantStatusUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    restaurant.is_open = data.is_open

    db.commit()
    db.refresh(restaurant)

    return {
        "message": "Restaurant status updated successfully.",
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "is_open": restaurant.is_open
    }


# 8. Activate or deactivate a delivery partner
@router.patch("/delivery-partners/{partner_id}/status")
def update_delivery_partner_status(
    partner_id: str,
    data: DeliveryPartnerStatusUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    partner = db.query(DeliveryPartner).filter(
        DeliveryPartner.id == partner_id
    ).first()

    if not partner:
        raise HTTPException(
            status_code=404,
            detail="Delivery partner not found."
        )

    partner.is_active = data.is_active

    # An inactive partner must not remain available for new orders.
    if not data.is_active:
        partner.is_available = False

    db.commit()
    db.refresh(partner)

    return {
        "message": "Delivery partner status updated successfully.",
        "partner_id": partner.id,
        "full_name": partner.full_name,
        "is_active": partner.is_active,
        "is_available": partner.is_available
    }

@router.patch("/orders/{order_id}/status")
def update_admin_order_status(
    order_id: str,
    data: AdminOrderStatusUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    allowed_transitions = {
        "PLACED": {"ACCEPTED"},
        "ACCEPTED": {"PREPARING"},
        "PREPARING": {"READY_FOR_PICKUP"},
    }

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    current_status = (order.status or "").upper()
    new_status = data.status.strip().upper()

    if new_status not in {"ACCEPTED", "PREPARING", "READY_FOR_PICKUP"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status"
        )

    if new_status not in allowed_transitions.get(current_status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot change order from {current_status} to {new_status}"
        )

    order.status = new_status

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "previous_status": current_status,
        "status": order.status
    }
    

# ===== RESTAURANT ACCOUNT RECOVERY MANAGEMENT =====

class RestaurantRecoveryReview(BaseModel):
    status: str
    ownership_verified: bool = False


# 1. View restaurant recovery requests
@router.get("/restaurant-recovery-requests")
def get_restaurant_recovery_requests(
    status: str = "PENDING",
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    query = db.query(RestaurantAccountRecoveryRequest)

    if status.upper() != "ALL":
        query = query.filter(
            RestaurantAccountRecoveryRequest.status == status.upper()
        )

    requests = query.order_by(
        RestaurantAccountRecoveryRequest.created_at.desc()
    ).all()

    result = []

    for request in requests:
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == request.restaurant_id
        ).first()

        result.append({
            "request_id": request.id,
            "restaurant_id": request.restaurant_id,
            "restaurant_name": restaurant.name if restaurant else None,
            "new_email": request.new_email,
            "reason": request.reason,
            "status": request.status,
            "created_at": (
                request.created_at.isoformat()
                if request.created_at else None
            ),
            "reviewed_at": (
                request.reviewed_at.isoformat()
                if request.reviewed_at else None
            )
        })

    return {
        "total_requests": len(result),
        "requests": result
    }


# 2. Approve or reject a recovery request
@router.patch("/restaurant-recovery-requests/{request_id}/review")
def review_restaurant_recovery_request(
    request_id: str,
    data: RestaurantRecoveryReview,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    decision = data.status.strip().upper()

    if decision not in {"APPROVED", "REJECTED"}:
        raise HTTPException(
            status_code=400,
            detail="Status must be APPROVED or REJECTED."
        )

    recovery = (
        db.query(RestaurantAccountRecoveryRequest)
        .filter(
            RestaurantAccountRecoveryRequest.id == request_id
        )
        .with_for_update()
        .first()
    )

    if not recovery:
        raise HTTPException(
            status_code=404,
            detail="Recovery request not found."
        )

    if recovery.status != "PENDING":
        raise HTTPException(
            status_code=409,
            detail="This recovery request has already been reviewed."
        )

    if decision == "APPROVED":

        # Admin must independently verify restaurant ownership.
        if not data.ownership_verified:
            raise HTTPException(
                status_code=400,
                detail="Verify restaurant ownership before approval."
            )

        account = (
            db.query(RestaurantAccount)
            .filter(
                RestaurantAccount.restaurant_id == recovery.restaurant_id
            )
            .with_for_update()
            .first()
        )

        if not account:
            raise HTTPException(
                status_code=404,
                detail="Existing restaurant account not found."
            )

        existing_email = db.query(RestaurantAccount).filter(
            RestaurantAccount.email == recovery.new_email,
            RestaurantAccount.id != account.id
        ).first()

        if existing_email:
            raise HTTPException(
                status_code=409,
                detail="This email is already used by another account."
            )

        # Update the existing account, never create a new one.
        account.email = recovery.new_email
        account.password_hash = recovery.new_password_hash

    recovery.status = decision
    recovery.reviewed_by = admin.id
    recovery.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(recovery)

    return {
        "message": (
            "Restaurant account recovery approved."
            if decision == "APPROVED"
            else "Restaurant account recovery rejected."
        ),
        "request_id": recovery.id,
        "restaurant_id": recovery.restaurant_id,
        "status": recovery.status
    }


# ===== ADMIN OFFER MANAGEMENT =====

class OfferCreateUpdate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str | None = None

    offer_category: str
    target: str
    trigger_type: str

    code: str | None = Field(default=None, max_length=50)

    discount_type: str
    discount_value: float = Field(gt=0)
    max_discount: float | None = Field(default=None, gt=0)
    min_order_value: float = Field(default=0, ge=0)

    start_at: datetime
    end_at: datetime

    usage_limit: int | None = Field(default=None, gt=0)
    is_active: bool = True

    # Advanced promotion settings
    eligibility_type: str = "ALL_CUSTOMERS"
    per_user_limit: int | None = Field(default=None, gt=0)

    restaurant_id: str | None = None

    offer_type: str = "DISCOUNT"
    buy_quantity: int | None = Field(default=None, gt=0)
    free_quantity: int | None = Field(default=None, gt=0)

    platform_funding_percent: float = Field(default=100, ge=0, le=100)
    restaurant_funding_percent: float = Field(default=0, ge=0, le=100)

    restaurant_participation_required: bool = False
    allow_platform_only: bool = True

    # Platform budget is in rupees
    platform_budget: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_offer(self):
        self.offer_category = self.offer_category.strip().upper()
        self.target = self.target.strip().upper()
        self.trigger_type = self.trigger_type.strip().upper()
        self.discount_type = self.discount_type.strip().upper()
        self.eligibility_type = self.eligibility_type.strip().upper()
        self.offer_type = self.offer_type.strip().upper()

        if self.offer_category not in {
            "COUPON", "FESTIVAL", "ORDER_VALUE"
        }:
            raise ValueError("Invalid offer category.")

        if self.target not in {"FOOD", "DELIVERY"}:
            raise ValueError("Target must be FOOD or DELIVERY.")

        if self.trigger_type not in {"COUPON", "AUTOMATIC"}:
            raise ValueError("Trigger must be COUPON or AUTOMATIC.")

        if self.discount_type not in {"FIXED", "PERCENTAGE"}:
            raise ValueError("Discount type must be FIXED or PERCENTAGE.")

        if self.discount_type == "PERCENTAGE" and self.discount_value > 100:
            raise ValueError("Percentage discount cannot exceed 100.")

        if self.max_discount is not None and self.discount_type != "PERCENTAGE":
            raise ValueError("Maximum discount is only for percentage offers.")

        if self.trigger_type == "COUPON":
            if not self.code or not self.code.strip():
                raise ValueError("Coupon offers require a coupon code.")
            self.code = self.code.strip().upper()
        else:
            self.code = None

        if self.end_at <= self.start_at:
            raise ValueError("End date must be after start date.")

        if self.eligibility_type not in {
            "ALL_CUSTOMERS",
            "NEW_CUSTOMERS",
            "EXISTING_CUSTOMERS"
        }:
            raise ValueError("Invalid customer eligibility type.")

        if self.offer_type not in {"DISCOUNT", "BOGO"}:
            raise ValueError("Offer type must be DISCOUNT or BOGO.")

        if self.offer_type == "BOGO":
            if self.buy_quantity is None or self.free_quantity is None:
                raise ValueError(
                    "BOGO offers require buy quantity and free quantity."
                )
        else:
            self.buy_quantity = None
            self.free_quantity = None

        # Platform and restaurant funding must total 100%.
        funding_total = (
            self.platform_funding_percent
            + self.restaurant_funding_percent
        )

        if abs(funding_total - 100) > 0.01:
            raise ValueError(
                "Platform and restaurant funding percentages must total 100."
            )

        if self.restaurant_id is None:
            if self.restaurant_funding_percent > 0:
                raise ValueError(
                    "Restaurant funding requires a restaurant ID."
                )

            if self.restaurant_participation_required:
                raise ValueError(
                    "Restaurant participation requires a restaurant ID."
                )

        if (
            self.restaurant_participation_required
            and self.restaurant_funding_percent <= 0
        ):
            raise ValueError(
                "Required restaurant participation must have a restaurant contribution."
            )

        if (
            self.restaurant_funding_percent > 0
            and not self.restaurant_participation_required
            and not self.allow_platform_only
        ):
            raise ValueError(
                "Enable platform-only funding or require restaurant participation."
            )

        return self


class OfferStatusUpdate(BaseModel):
    is_active: bool


def offer_response(offer: Offer):
    return {
        "id": offer.id,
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

        "usage_limit": offer.usage_limit,
        "usage_count": offer.usage_count,
        "is_active": offer.is_active,

        # Advanced promotion settings
        "eligibility_type": offer.eligibility_type,
        "per_user_limit": offer.per_user_limit,
        "restaurant_id": offer.restaurant_id,

        "offer_type": offer.offer_type,
        "buy_quantity": offer.buy_quantity,
        "free_quantity": offer.free_quantity,

        "platform_funding_percent": offer.platform_funding_percent,
        "restaurant_funding_percent": offer.restaurant_funding_percent,
        "restaurant_participation_required": (
            offer.restaurant_participation_required
        ),
        "allow_platform_only": offer.allow_platform_only,

        "platform_budget": offer.platform_budget,
        "platform_spent": offer.platform_spent,
        "platform_reserved": offer.platform_reserved,

        "created_at": (
            offer.created_at.isoformat()
            if offer.created_at else None
        )
    }


# 1. Create offer

# 1. Create offer
@router.post("/offers", status_code=201)
def create_offer(
    data: OfferCreateUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    # Check duplicate coupon code
    if data.code:
        existing = db.query(Offer).filter(
            func.upper(Offer.code) == data.code
        ).first()

        if existing:
            raise HTTPException(
                status_code=409,
                detail="This coupon code already exists."
            )

    # Validate restaurant if one is selected
    if data.restaurant_id:
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == data.restaurant_id
        ).first()

        if not restaurant:
            raise HTTPException(
                status_code=404,
                detail="Selected restaurant not found."
            )

    # Create offer for both coupon and automatic promotions
    offer = Offer(
        title=data.title.strip(),
        description=data.description,

        offer_category=data.offer_category,
        target=data.target,
        trigger_type=data.trigger_type,
        code=data.code,

        discount_type=data.discount_type,
        discount_value=data.discount_value,
        max_discount=data.max_discount,
        min_order_value=data.min_order_value,

        start_at=data.start_at,
        end_at=data.end_at,

        usage_limit=data.usage_limit,
        is_active=data.is_active,

        # Customer eligibility
        eligibility_type=data.eligibility_type,
        per_user_limit=data.per_user_limit,

        # Restaurant settings
        restaurant_id=data.restaurant_id,

        # Discount type
        offer_type=data.offer_type,
        buy_quantity=data.buy_quantity,
        free_quantity=data.free_quantity,

        # Funding settings
        platform_funding_percent=data.platform_funding_percent,
        restaurant_funding_percent=data.restaurant_funding_percent,
        restaurant_participation_required=(
            data.restaurant_participation_required
        ),
        allow_platform_only=data.allow_platform_only,

        # Platform budget
        platform_budget=data.platform_budget
    )

    db.add(offer)
    db.commit()
    db.refresh(offer)

    return {
        "message": "Offer created successfully.",
        "offer": offer_response(offer)
    }



# 2. View all offers
@router.get("/offers")
def get_admin_offers(
    status: str = "ALL",
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    query = db.query(Offer)

    if status.upper() == "ACTIVE":
        query = query.filter(Offer.is_active.is_(True))
    elif status.upper() == "INACTIVE":
        query = query.filter(Offer.is_active.is_(False))
    elif status.upper() != "ALL":
        raise HTTPException(
            status_code=400,
            detail="Status must be ALL, ACTIVE or INACTIVE."
        )

    offers = query.order_by(Offer.created_at.desc()).all()

    return {
        "total_offers": len(offers),
        "offers": [offer_response(o) for o in offers]
    }


# 3. View one offer
@router.get("/offers/{offer_id}")
def get_admin_offer(
    offer_id: str,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    offer = db.query(Offer).filter(
        Offer.id == offer_id
    ).first()

    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found.")

    return offer_response(offer)


# 4. Edit offer
@router.put("/offers/{offer_id}")
def update_admin_offer(
    offer_id: str,
    data: OfferCreateUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    offer = db.query(Offer).filter(
        Offer.id == offer_id
    ).with_for_update().first()

    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found.")

    if data.code:
        existing = db.query(Offer).filter(
            func.upper(Offer.code) == data.code,
            Offer.id != offer_id
        ).first()

        if existing:
            raise HTTPException(
                status_code=409,
                detail="This coupon code already exists."
            )
    if data.restaurant_id:
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == data.restaurant_id
        ).first()

        if not restaurant:
            raise HTTPException(
                status_code=404,
                detail="Selected restaurant not found."
            )
    
    offer.title = data.title.strip()
    offer.description = data.description
    offer.offer_category = data.offer_category
    offer.target = data.target
    offer.trigger_type = data.trigger_type
    offer.code = data.code
    offer.discount_type = data.discount_type
    offer.discount_value = data.discount_value
    offer.max_discount = data.max_discount
    offer.min_order_value = data.min_order_value
    offer.start_at = data.start_at
    offer.end_at = data.end_at
    offer.usage_limit = data.usage_limit
    offer.is_active = data.is_active
        # Update advanced promotion settings
    offer.eligibility_type = data.eligibility_type
    offer.per_user_limit = data.per_user_limit
    offer.restaurant_id = data.restaurant_id

    offer.offer_type = data.offer_type
    offer.buy_quantity = data.buy_quantity
    offer.free_quantity = data.free_quantity

    offer.platform_funding_percent = data.platform_funding_percent
    offer.restaurant_funding_percent = data.restaurant_funding_percent
    offer.restaurant_participation_required = (
        data.restaurant_participation_required
    )
    offer.allow_platform_only = data.allow_platform_only

    offer.platform_budget = data.platform_budget

    db.commit()
    db.refresh(offer)

    return {
        "message": "Offer updated successfully.",
        "offer": offer_response(offer)
    }


# 5. Activate or deactivate offer
@router.patch("/offers/{offer_id}/status")
def update_offer_status(
    offer_id: str,
    data: OfferStatusUpdate,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    offer = db.query(Offer).filter(
        Offer.id == offer_id
    ).first()

    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found.")

    offer.is_active = data.is_active

    db.commit()
    db.refresh(offer)

    return {
        "message": "Offer status updated successfully.",
        "offer_id": offer.id,
        "is_active": offer.is_active
    }


# 6. Delete offer
@router.delete("/offers/{offer_id}")
def delete_admin_offer(
    offer_id: str,
    admin: AdminAccount = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    offer = db.query(Offer).filter(
        Offer.id == offer_id
    ).first()

    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found.")

    # Keep historical order and confirmation references safe.
    if db.query(Order).filter(Order.offer_id == offer_id).first():
        raise HTTPException(
            status_code=409,
            detail="This offer is linked to an order. Deactivate it instead."
        )

    from app.models.models import OrderConfirmation

    if db.query(OrderConfirmation).filter(
        OrderConfirmation.offer_id == offer_id
    ).first():
        raise HTTPException(
            status_code=409,
            detail="This offer is linked to an order confirmation. Deactivate it instead."
        )

    db.delete(offer)
    db.commit()

    return {"message": "Offer deleted successfully."}
