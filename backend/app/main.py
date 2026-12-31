
import secrets
import logging
import sys
from pathlib import Path

from app.routers.offers import router as offers_router
from app.routers.admin import router as admin_router
from app.password_reset import router as password_reset_router
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import text
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from app.admin_auth import router as admin_auth_router
from app.routers.payments import router as payments_router

from app.config import settings
from app.database import engine, get_db
from app.models.models import (
    User,
    Order,
    Restaurant,
    DeliveryAssignment,
    DeliveryPartner,
    Payment,
    RestaurantAccountRecoveryRequest,
)

from app.auth import get_current_user, bearer_scheme
from app.delivery_auth import router as delivery_auth_router
from app.restaurant_auth import router as restaurant_auth_router

from app.routers.delivery import router as delivery_router
from app.routers.restaurant_manage import router as restaurant_manage_router
from app.routers.restaurants import router as restaurants_router
from app.routers.menu import router as menu_router
from app.routers.cart import router as cart_router


# ==========================================
# IMPORT AI AGENT
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.genie import chat_with_genie


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title=settings.app_name,
    version="0.1.0"
)

UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://twiggy-genie-frontend-4nyy.onrender.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


# ==========================================
# ROOT
# ==========================================

@app.get("/")
def root():
    return {
        "message": "Welcome to Twiggy Genie API",
        "status": "running",
        "docs": "/docs"
    }


# ==========================================
# REGISTER ROUTERS
# ==========================================

app.include_router(restaurants_router)
app.include_router(menu_router)
app.include_router(cart_router)
app.include_router(offers_router)
app.include_router(payments_router)
app.include_router(restaurant_auth_router)
app.include_router(restaurant_manage_router)
app.include_router(delivery_auth_router)
app.include_router(delivery_router)
app.include_router(password_reset_router)
app.include_router(admin_auth_router)
app.include_router(admin_router)


# ==========================================
# REQUEST MODELS
# ==========================================

class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = 500


class CustomerRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=10, max_length=20)
    city: str


class CustomerLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class AddressRequest(BaseModel):
    line1: str
    line2: str | None = None
    city: str
    state: str
    pincode: str
    latitude: float | None = None
    longitude: float | None = None

class BudgetUpdateRequest(BaseModel):
    budget: int = Field(gt=0)
    
class CustomerProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=10, max_length=20)
    city: str = Field(min_length=2, max_length=100)
    diet: str
    budget: int = Field(gt=0)

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list = Field(default_factory=list)


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return {
        "status": "ok",
        "database": "connected"
    }


# ==========================================
# CUSTOMER REGISTRATION
# ==========================================

@app.post("/api/auth/register")
def register_customer(
    request: CustomerRegisterRequest,
    db: Session = Depends(get_db)
):
    email = str(request.email).strip().lower()

    if not request.city.strip():
        raise HTTPException(status_code=400, detail="City cannot be empty.")

    phone = "".join(ch for ch in request.phone if ch not in " ()-")
    if not phone.lstrip("+").isdigit() or not 10 <= len(phone.lstrip("+")) <= 15:
        raise HTTPException(status_code=400, detail="Enter a valid phone number with 10 to 15 digits.")

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered."
        )

    user = User(
        email=email,
        password_hash=pwd_context.hash(request.password),
        full_name=request.full_name.strip(),
        phone=phone,
        api_token=secrets.token_urlsafe(32),
        diet="nonveg",
        allergens=[],
        city=request.city.strip(),
        default_budget=500
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

    except Exception:
        db.rollback()
        logging.exception("Customer registration failed")
        raise HTTPException(
            status_code=500,
            detail="Customer registration failed."
        )

    return {
        "message": "Registration successful.",
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone
    }


# ==========================================
# CUSTOMER LOGIN
# ==========================================

@app.post("/api/auth/login")
def login_customer(
    request: CustomerLoginRequest,
    db: Session = Depends(get_db)
):
    email = str(request.email).strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not user.password_hash:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    try:
        password_valid = pwd_context.verify(
            request.password,
            user.password_hash
        )
    except (ValueError, TypeError):
        password_valid = False

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if not user.api_token:
        user.api_token = secrets.token_urlsafe(32)

        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail="Could not create authentication session."
            )

    return {
        "message": "Login successful.",
        "access_token": user.api_token,
        "token_type": "bearer",
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email
    }


# ==========================================
# CREATE EVALUATION USER
# ==========================================

@app.post("/api/eval/token")
def create_eval_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    allowed_diets = {
        "veg",
        "jain",
        "eggetarian",
        "nonveg"
    }

    diet = request.diet.lower().strip()

    if diet not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Diet must be veg, jain, eggetarian, or nonveg"
        )

    if not request.city.strip():
        raise HTTPException(
            status_code=400,
            detail="City cannot be empty"
        )

    if request.budget <= 0:
        raise HTTPException(
            status_code=400,
            detail="Budget must be greater than zero"
        )

    token = secrets.token_urlsafe(32)

    user = User(
        api_token=token,
        diet=diet,
        allergens=request.allergens,
        city=request.city.strip(),
        default_budget=request.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "token": token,
        "user_id": user.id,
        "diet": user.diet,
        "allergens": user.allergens,
        "city": user.city,
        "budget": user.default_budget
    }


# ==========================================
# CUSTOMER PROFILE
# ==========================================

@app.get("/api/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "user_id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": current_user.default_budget,
        "address": current_user.address
    }
    
# ==========================================
# UPDATE CUSTOMER PROFILE
# ==========================================

@app.put("/api/me/profile")
def update_my_profile(
    request: CustomerProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    full_name = request.full_name.strip()
    phone = "".join(
        ch for ch in request.phone if ch not in " ()-"
    )
    city = request.city.strip()
    diet = request.diet.strip().lower()

    # Validate full name
    if len(full_name) < 2:
        raise HTTPException(
            status_code=400,
            detail="Full name must contain at least 2 characters."
        )

    # Validate phone number
    digits = phone.lstrip("+")

    if not digits.isdigit() or not 10 <= len(digits) <= 15:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid phone number with 10 to 15 digits."
        )

    # Only Veg and Non-Veg are allowed in profile editing
    if diet not in {"veg", "nonveg"}:
        raise HTTPException(
            status_code=400,
            detail="Food preference must be veg or nonveg."
        )

    if not city:
        raise HTTPException(
            status_code=400,
            detail="City cannot be empty."
        )

    # Clear saved address when registered city changes
    city_changed = (
        city.lower() != current_user.city.strip().lower()
    )

    current_user.full_name = full_name
    current_user.phone = phone
    current_user.city = city
    current_user.diet = diet
    current_user.default_budget = request.budget

    if city_changed:
        current_user.address = None

    try:
        db.commit()
        db.refresh(current_user)

    except Exception:
        db.rollback()
        logging.exception("Customer profile update failed")

        raise HTTPException(
            status_code=500,
            detail="Could not update your profile."
        )

    return {
        "message": "Profile updated successfully.",
        "user_id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": current_user.default_budget,
        "address": current_user.address
    }

# ==========================================
# UPDATE CUSTOMER BUDGET
# ==========================================

@app.put("/api/me/budget")
def update_my_budget(
    request: BudgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.default_budget = request.budget

    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        logging.exception("Customer budget update failed")
        raise HTTPException(
            status_code=500,
            detail="Could not update your budget."
        )

    return {
        "success": True,
        "message": "Your budget was updated successfully.",
        "budget": current_user.default_budget
    }
# ==========================================
# UPDATE DELIVERY ADDRESS
# ==========================================

@app.put("/api/me/address")
def update_address(
    request: AddressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not all([
        request.line1.strip(),
        request.city.strip(),
        request.state.strip(),
        request.pincode.strip()
    ]):
        raise HTTPException(
            status_code=400,
            detail="Required address fields cannot be empty."
        )

    if (
        not request.pincode.strip().isdigit()
        or len(request.pincode.strip()) != 6
    ):
        raise HTTPException(
            status_code=400,
            detail="PIN code must contain exactly 6 digits."
        )

    if (
        request.city.strip().lower()
        != current_user.city.strip().lower()
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Delivery address city must match your registered city: "
                f"{current_user.city}."
            )
        )

    current_user.address = {
        "line1": request.line1.strip(),
        "line2": request.line2.strip() if request.line2 else None,
        "city": request.city.strip(),
        "state": request.state.strip(),
        "pincode": request.pincode.strip(),
        "latitude": request.latitude,
        "longitude": request.longitude,
    }

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Delivery address saved successfully.",
        "address": current_user.address,
    }


# ==========================================
# TWIGGY GENIE AI CHAT
# ==========================================

@app.post("/api/chat")
async def chat_with_twiggy(
    request: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
):
    try:
        result = await chat_with_genie(
            message=request.message,
            customer_token=credentials.credentials,
            chat_history=request.history
        )

        return {
            "reply": result["reply"],
            "history": result["history"]
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logging.exception("Twiggy Genie chat failed")

        raise HTTPException(
            status_code=500,
            detail="Twiggy Genie is temporarily unavailable."
        )


# ==========================================
# CUSTOMER ORDER TRACKING
# ==========================================

def build_customer_order_response(order, db: Session):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == order.restaurant_id
    ).first() if order.restaurant_id else None

    # GET PAYMENT DETAILS
    payment = db.query(Payment).filter(
        Payment.order_id == order.id
    ).first()

    assignment = db.query(DeliveryAssignment).filter(
        DeliveryAssignment.order_id == order.id
    ).first()

    partner = None

    if assignment:
        partner = db.query(DeliveryPartner).filter(
            DeliveryPartner.id == assignment.partner_id
        ).first()

    return {
        "order_id": order.id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "peak_fee": order.peak_fee or 0,
        "surge_fee": order.surge_fee or 0,
        "offer_discount": order.offer_discount or 0,
        "offer_code": order.offer_code,
        "delivery_distance_km": order.delivery_distance_km or 0,
        "total": order.total,
        # PAYMENT AND REFUND DETAILS
        "payment": {
            "method": payment.method,
            "status": payment.status,
            "provider": payment.provider,
            "amount_paise": payment.amount_paise,
            "razorpay_payment_id": payment.razorpay_payment_id,

            # Razorpay refund information
            "refund_status": payment.refund_status or "NONE",
            "razorpay_refund_id": payment.razorpay_refund_id,
            "refunded_at": (
                payment.refunded_at.isoformat()
                if payment.refunded_at else None
            ),
        } if payment else None,

        "delivery_address": order.delivery_address,
        "created_at": (
            order.created_at.isoformat()
            if order.created_at else None
        ),
        "restaurant": {
            "restaurant_id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
        } if restaurant else None,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "unit_price": item.unit_price,
                "quantity": item.quantity,
                "item_total": item.unit_price * item.quantity,
            }
            for item in order.items
        ],
        "delivery": {
            "assignment_status": assignment.status,
            "partner_id": partner.id if partner else None,
            "partner_name": partner.full_name if partner else None,
            "partner_phone": partner.phone if partner else None,
            "assigned_at": (
                assignment.assigned_at.isoformat()
                if assignment.assigned_at else None
            ),
            "picked_up_at": (
                assignment.picked_up_at.isoformat()
                if assignment.picked_up_at else None
            ),
            "delivered_at": (
                assignment.delivered_at.isoformat()
                if assignment.delivered_at else None
            ),
        } if assignment else None,
    }

@app.get("/api/orders")
def get_customer_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )

    return {
        "total_orders": len(orders),
        "orders": [
            build_customer_order_response(order, db)
            for order in orders
        ],
    }


@app.get("/api/orders/{order_id}")
def get_customer_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id,
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return build_customer_order_response(order, db)
