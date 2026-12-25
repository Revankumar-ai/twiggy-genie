
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings
from app.database import get_db
from app.models.models import DeliveryPartner


router = APIRouter(
    prefix="/api/delivery/auth",
    tags=["Delivery Partner Authentication"]
)

bearer_scheme = HTTPBearer()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class DeliveryPartnerSignupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str
    password: str = Field(min_length=8, max_length=72)
    phone: str | None = None
    city: str


class DeliveryPartnerLoginRequest(BaseModel):
    email: str
    password: str


def create_delivery_access_token(partner_id: str):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )

    payload = {
        "sub": partner_id,
        "type": "delivery",
        "exp": expire
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm
    )


def get_current_delivery_partner(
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

        if payload.get("type") != "delivery":
            raise HTTPException(
                status_code=401,
                detail="Invalid delivery partner token"
            )

        partner_id = payload.get("sub")

        if not partner_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid delivery partner token"
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    partner = db.query(DeliveryPartner).filter(
        DeliveryPartner.id == partner_id,
        DeliveryPartner.is_active == True
    ).first()

    if not partner:
        raise HTTPException(
            status_code=401,
            detail="Delivery partner not found or inactive"
        )

    return partner


@router.post("/signup")
def delivery_partner_signup(
    request: DeliveryPartnerSignupRequest,
    db: Session = Depends(get_db)
):
    email = request.email.strip().lower()

    existing = db.query(DeliveryPartner).filter(
        DeliveryPartner.email == email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    partner = DeliveryPartner(
        full_name=request.full_name.strip(),
        email=email,
        password_hash=pwd_context.hash(request.password),
        phone=request.phone,
        city=request.city.strip(),
        is_available=True,
        is_active=True
    )

    db.add(partner)
    db.commit()
    db.refresh(partner)

    return {
        "message": "Delivery partner registered successfully",
        "partner_id": partner.id,
        "full_name": partner.full_name,
        "email": partner.email,
        "city": partner.city
    }


@router.post("/login")
def delivery_partner_login(
    request: DeliveryPartnerLoginRequest,
    db: Session = Depends(get_db)
):
    email = request.email.strip().lower()

    partner = db.query(DeliveryPartner).filter(
        DeliveryPartner.email == email
    ).first()

    if not partner or not pwd_context.verify(
        request.password,
        partner.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not partner.is_active:
        raise HTTPException(
            status_code=403,
            detail="Delivery partner account is inactive"
        )

    token = create_delivery_access_token(partner.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "partner_id": partner.id,
        "full_name": partner.full_name,
        "city": partner.city,
        "is_available": partner.is_available
    }


@router.get("/me")
def get_delivery_partner_profile(
    partner=Depends(get_current_delivery_partner)
):
    return {
        "partner_id": partner.id,
        "full_name": partner.full_name,
        "email": partner.email,
        "phone": partner.phone,
        "city": partner.city,
        "is_available": partner.is_available,
        "is_active": partner.is_active
    }
