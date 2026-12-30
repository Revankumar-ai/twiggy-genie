
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.models import Restaurant, RestaurantAccount, RestaurantAccountRecoveryRequest


router = APIRouter(
    prefix="/api/restaurant/auth",
    tags=["Restaurant Authentication"]
)

bearer_scheme = HTTPBearer()


class RestaurantSignupRequest(BaseModel):
    restaurant_id: str
    email: str
    password: str = Field(min_length=8, max_length=72)
    full_name: str


class RestaurantLoginRequest(BaseModel):
    email: str
    password: str

class RestaurantEmailUpdateRequest(BaseModel):
    new_email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=72)

class RestaurantAccountRecoveryRequestSchema(BaseModel):
    restaurant_id: str
    new_email: str = Field(min_length=5, max_length=255)
    new_password: str = Field(min_length=8, max_length=72)
    reason: str = Field(min_length=10, max_length=500)

def create_access_token(account_id: str):
    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )

    payload = {
        "sub": str(account_id),
        "type": "restaurant",
        "exp": expiry
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm
    )


def get_current_restaurant_account(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    if payload.get("type") != "restaurant":
        raise HTTPException(
            status_code=403,
            detail="Restaurant authentication required"
        )

    account = db.query(RestaurantAccount).filter(
        RestaurantAccount.id == payload.get("sub")
    ).first()

    if not account or not account.is_active:
        raise HTTPException(
            status_code=401,
            detail="Restaurant account not found or inactive"
        )

    return account


@router.post("/signup")
def restaurant_signup(
    request: RestaurantSignupRequest,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == request.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    existing_email = db.query(RestaurantAccount).filter(
        RestaurantAccount.email == request.email.lower()
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    existing_restaurant = db.query(RestaurantAccount).filter(
        RestaurantAccount.restaurant_id == request.restaurant_id
    ).first()

    if existing_restaurant:
        raise HTTPException(
            status_code=409,
            detail="This restaurant already has an account"
        )

    password_hash = bcrypt.hashpw(
        request.password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    account = RestaurantAccount(
        restaurant_id=request.restaurant_id,
        email=request.email.lower(),
        password_hash=password_hash,
        full_name=request.full_name,
        is_active=True
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return {
        "message": "Restaurant account created successfully",
        "account_id": str(account.id),
        "restaurant_id": str(account.restaurant_id),
        "email": account.email
    }


@router.post("/login")
def restaurant_login(
    request: RestaurantLoginRequest,
    db: Session = Depends(get_db)
):
    account = db.query(RestaurantAccount).filter(
        RestaurantAccount.email == request.email.lower()
    ).first()

    if not account or not bcrypt.checkpw(
        request.password.encode("utf-8"),
        account.password_hash.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not account.is_active:
        raise HTTPException(
            status_code=403,
            detail="Restaurant account is inactive"
        )

    token = create_access_token(account.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "account_id": str(account.id),
        "restaurant_id": str(account.restaurant_id)
    }


@router.get("/me")
def restaurant_me(
    account: RestaurantAccount = Depends(get_current_restaurant_account)
):
    return {
        "account_id": str(account.id),
        "restaurant_id": str(account.restaurant_id),
        "email": account.email,
        "full_name": account.full_name,
        "is_active": account.is_active
    }

@router.patch("/email")
def update_restaurant_email(
    request: RestaurantEmailUpdateRequest,
    account: RestaurantAccount = Depends(get_current_restaurant_account),
    db: Session = Depends(get_db)
):
    new_email = request.new_email.strip().lower()

    if "@" not in new_email or "." not in new_email.split("@")[-1]:
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address"
        )

    if not bcrypt.checkpw(
        request.password.encode("utf-8"),
        account.password_hash.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect password"
        )

    existing_account = db.query(RestaurantAccount).filter(
        RestaurantAccount.email == new_email,
        RestaurantAccount.id != account.id
    ).first()

    if existing_account:
        raise HTTPException(
            status_code=409,
            detail="This email is already registered"
        )

    account.email = new_email

    db.commit()
    db.refresh(account)

    return {
        "message": "Restaurant email updated successfully",
        "account_id": str(account.id),
        "restaurant_id": str(account.restaurant_id),
        "new_email": account.email
    }
    
@router.post("/recovery/request")
def request_restaurant_account_recovery(
    request: RestaurantAccountRecoveryRequestSchema,
    db: Session = Depends(get_db)
):
    restaurant_id = request.restaurant_id.strip()
    new_email = request.new_email.strip().lower()

    # Check email format
    if "@" not in new_email or "." not in new_email.split("@")[-1]:
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address"
        )

    # Check restaurant exists
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    # Check existing restaurant account
    account = db.query(RestaurantAccount).filter(
        RestaurantAccount.restaurant_id == restaurant_id
    ).first()

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Restaurant account not found"
        )

    # Check whether new email is already registered
    existing_email = db.query(RestaurantAccount).filter(
        RestaurantAccount.email == new_email
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=409,
            detail="This email is already registered"
        )

    # Prevent duplicate pending requests
    pending_request = db.query(
        RestaurantAccountRecoveryRequest
    ).filter(
        RestaurantAccountRecoveryRequest.restaurant_id == restaurant_id,
        RestaurantAccountRecoveryRequest.status == "PENDING"
    ).first()

    if pending_request:
        raise HTTPException(
            status_code=409,
            detail="A recovery request is already pending admin approval"
        )

    # Hash the new password
    password_hash = bcrypt.hashpw(
        request.new_password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    recovery = RestaurantAccountRecoveryRequest(
        restaurant_id=restaurant_id,
        new_email=new_email,
        new_password_hash=password_hash,
        reason=request.reason.strip(),
        status="PENDING"
    )

    db.add(recovery)
    db.commit()
    db.refresh(recovery)

    return {
        "message": "Recovery request submitted. Waiting for admin approval.",
        "request_id": recovery.id,
        "restaurant_id": restaurant_id,
        "status": recovery.status
    }
    
@router.get("/demo/restaurants")
def get_demo_restaurants(
    db: Session = Depends(get_db)
):
    if not settings.demo_mode:
        raise HTTPException(
            status_code=403,
            detail="Demo mode is disabled"
        )

    results = (
        db.query(Restaurant, RestaurantAccount)
        .join(
            RestaurantAccount,
            RestaurantAccount.restaurant_id == Restaurant.id
        )
        .filter(
            RestaurantAccount.email.endswith("@twiggy.demo"),
            RestaurantAccount.is_active.is_(True)
        )
        .order_by(Restaurant.name)
        .all()
    )

    return {
        "count": len(results),
        "restaurants": [
            {
                "id": str(restaurant.id),
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band
            }
            for restaurant, account in results
        ]
    }


@router.post("/demo/login/{restaurant_id}")
def demo_restaurant_login(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    if not settings.demo_mode:
        raise HTTPException(
            status_code=403,
            detail="Demo mode is disabled"
        )

    account = (
        db.query(RestaurantAccount)
        .filter(
            RestaurantAccount.restaurant_id == restaurant_id,
            RestaurantAccount.email.endswith("@twiggy.demo"),
            RestaurantAccount.is_active.is_(True)
        )
        .first()
    )

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Demo account not found for this restaurant"
        )

    token = create_access_token(account.id)

    return {
        "message": "Demo login successful",
        "access_token": token,
        "token_type": "bearer",
        "account_id": str(account.id),
        "restaurant_id": str(account.restaurant_id)
    }
