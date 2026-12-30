
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings
from app.database import get_db
from app.models.models import AdminAccount


router = APIRouter(
    prefix="/api/admin/auth",
    tags=["Admin Authentication"]
)

bearer_scheme = HTTPBearer()

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


def create_admin_access_token(admin_id: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )

    payload = {
        "sub": admin_id,
        "type": "admin",
        "exp": expires_at
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm
    )


def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> AdminAccount:

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )

        if payload.get("type") != "admin":
            raise HTTPException(
                status_code=403,
                detail="Admin access required."
            )

        admin_id = payload.get("sub")

        if not admin_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid admin token."
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired admin token."
        )

    admin = db.query(AdminAccount).filter(
        AdminAccount.id == admin_id
    ).first()

    if not admin or not admin.is_active:
        raise HTTPException(
            status_code=401,
            detail="Admin account is inactive or not found."
        )

    return admin


@router.post("/login")
def admin_login(
    request: AdminLoginRequest,
    db: Session = Depends(get_db)
):
    email = str(request.email).strip().lower()

    admin = db.query(AdminAccount).filter(
        AdminAccount.email == email
    ).first()

    if not admin or not admin.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    try:
        password_valid = pwd_context.verify(
            request.password,
            admin.password_hash
        )
    except (ValueError, TypeError):
        password_valid = False

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    access_token = create_admin_access_token(admin.id)

    return {
        "message": "Admin login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "admin": {
            "id": admin.id,
            "full_name": admin.full_name,
            "email": admin.email
        }
    }


@router.get("/me")
def get_admin_profile(
    current_admin: AdminAccount = Depends(get_current_admin)
):
    return {
        "id": current_admin.id,
        "full_name": current_admin.full_name,
        "email": current_admin.email,
        "is_active": current_admin.is_active
    }

