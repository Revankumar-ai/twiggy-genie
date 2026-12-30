
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from passlib.context import CryptContext

from app.config import settings
from app.database import get_db
from app.email_service import send_otp_email
from app.models.models import (
    User,
    RestaurantAccount,
    DeliveryPartner,
    AdminAccount,
    PasswordResetOTP,
)

import logging

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/auth/password",
    tags=["Password Recovery"],
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ACCOUNT_TYPES = ("customer", "restaurant", "delivery", "admin")


class ForgotPasswordRequest(BaseModel):
    account_type: str
    email: EmailStr


class VerifyOTPRequest(BaseModel):
    account_type: str
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ResetPasswordRequest(BaseModel):
    account_type: str
    email: EmailStr
    reset_token: str
    new_password: str = Field(min_length=8, max_length=72)


def utc_now():
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_account_type(account_type: str):
    if account_type not in ACCOUNT_TYPES:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid account type")


def get_account(db: Session, account_type: str, email: str):
    if account_type == "customer":
        return db.query(User).filter(
            User.email == email
        ).first()

    if account_type == "restaurant":
        account = db.query(RestaurantAccount).filter(
            RestaurantAccount.email == email
        ).first()

        if account and not account.is_active:
            return None

        return account

    if account_type == "delivery":
        account = db.query(DeliveryPartner).filter(
            DeliveryPartner.email == email
        ).first()

        if account and not account.is_active:
            return None

        return account
    if account_type == "admin":
        account = db.query(AdminAccount).filter(
            AdminAccount.email == email
        ).first()

        if account and not account.is_active:
            return None

        return account

    return None


def get_account_by_id(db: Session, account_type: str, account_id: str):
    if account_type == "customer":
        return db.query(User).filter(User.id == account_id).first()

    if account_type == "restaurant":
        return db.query(RestaurantAccount).filter(
            RestaurantAccount.id == account_id
        ).first()

    if account_type == "delivery":
        return db.query(DeliveryPartner).filter(
            DeliveryPartner.id == account_id
        ).first()
    if account_type == "admin":
        return db.query(AdminAccount).filter(
            AdminAccount.id == account_id
        ).first()

    return None


def keyed_hash(value: str) -> str:
    return hmac.new(
        settings.otp_secret_key.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def make_otp_hash(account_type: str, account_id: str, otp: str) -> str:
    return keyed_hash(f"otp:{account_type}:{account_id}:{otp}")


def make_reset_token_hash(token: str) -> str:
    return keyed_hash(f"reset:{token}")


@router.post("/forgot")
def request_password_reset(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    account_type = request.account_type.strip().lower()
    email = normalize_email(str(request.email))

    validate_account_type(account_type)

    # Always return the same public message to avoid revealing
    # whether an email address is registered.
    generic_response = {
        "message": (
            "If an active account exists for this email, "
            "a password reset OTP will be sent."
        )
    }

    account = get_account(db, account_type, email)

    if not account:
        return generic_response

    now = utc_now()

    latest = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.account_type == account_type,
        PasswordResetOTP.account_id == account.id,
        PasswordResetOTP.used_at.is_(None),
    ).order_by(
        PasswordResetOTP.created_at.desc()
    ).first()

    if latest:
        elapsed = (now - latest.last_sent_at).total_seconds()

        if elapsed < settings.otp_resend_seconds:
            return generic_response

        # Invalidate the previous OTP before issuing a new one.
        latest.used_at = now

    otp = f"{secrets.randbelow(1_000_000):06d}"

    otp_record = PasswordResetOTP(
        account_type=account_type,
        account_id=account.id,
        email=email,
        otp_hash=make_otp_hash(account_type, account.id, otp),
        expires_at=now + timedelta(minutes=settings.otp_expire_minutes),
        attempts=0,
        last_sent_at=now,
    )

    db.add(otp_record)
    db.commit()

    try:
        send_otp_email(email, otp)
        logger.info("Password reset OTP email sent successfully")

    except Exception:
        logger.exception("Password reset OTP email delivery failed")

        otp_record.used_at = utc_now()
        db.commit()

    return generic_response


@router.post("/verify")
def verify_password_reset_otp(
    request: VerifyOTPRequest,
    db: Session = Depends(get_db),
):
    account_type = request.account_type.strip().lower()
    email = normalize_email(str(request.email))

    validate_account_type(account_type)

    record = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.account_type == account_type,
        PasswordResetOTP.email == email,
        PasswordResetOTP.used_at.is_(None),
        PasswordResetOTP.verified_at.is_(None),
    ).order_by(
        PasswordResetOTP.created_at.desc()
    ).first()

    if not record:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    now = utc_now()

    if record.expires_at <= now or record.attempts >= settings.otp_max_attempts:
        record.used_at = now
        db.commit()

        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    expected_hash = make_otp_hash(
        account_type,
        record.account_id,
        request.otp,
    )

    if not hmac.compare_digest(record.otp_hash, expected_hash):
        record.attempts += 1

        if record.attempts >= settings.otp_max_attempts:
            record.used_at = now

        db.commit()

        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    account = get_account_by_id(db, account_type, record.account_id)

    if not account or normalize_email(account.email or "") != email:
        record.used_at = now
        db.commit()

        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    if account_type in ("restaurant", "delivery", "admin") and not account.is_active:
        record.used_at = now
        db.commit()

        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    reset_token = secrets.token_urlsafe(32)

    record.verified_at = now
    record.reset_token_hash = make_reset_token_hash(reset_token)
    record.reset_token_expires_at = now + timedelta(minutes=10)

    db.commit()

    return {
        "message": "OTP verified successfully",
        "reset_token": reset_token,
        "expires_in_minutes": 10,
    }


@router.post("/reset")
def reset_account_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    account_type = request.account_type.strip().lower()
    email = normalize_email(str(request.email))

    validate_account_type(account_type)

    token_hash = make_reset_token_hash(request.reset_token)

    record = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.account_type == account_type,
        PasswordResetOTP.email == email,
        PasswordResetOTP.reset_token_hash == token_hash,
        PasswordResetOTP.verified_at.is_not(None),
        PasswordResetOTP.used_at.is_(None),
    ).order_by(
        PasswordResetOTP.created_at.desc()
    ).first()

    now = utc_now()

    if (
        not record
        or not record.reset_token_expires_at
        or record.reset_token_expires_at <= now
    ):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired password reset session",
        )

    account = get_account_by_id(db, account_type, record.account_id)

    if not account or normalize_email(account.email or "") != email:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired password reset session",
        )

    if account_type in ("restaurant", "delivery") and not account.is_active:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired password reset session",
        )

    # Passlib bcrypt hashes are compatible with the existing
    # customer, restaurant and delivery bcrypt login checks.
    account.password_hash = pwd_context.hash(request.new_password)

    record.used_at = now
    record.reset_token_hash = None
    record.reset_token_expires_at = None

    # Invalidate any other outstanding reset records for this account.
    db.query(PasswordResetOTP).filter(
        PasswordResetOTP.account_type == account_type,
        PasswordResetOTP.account_id == account.id,
        PasswordResetOTP.id != record.id,
        PasswordResetOTP.used_at.is_(None),
    ).update(
        {"used_at": now},
        synchronize_session=False,
    )

    db.commit()

    return {
        "message": "Password reset successfully. Please log in with your new password."
    }
