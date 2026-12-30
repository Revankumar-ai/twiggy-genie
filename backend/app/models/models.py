
from datetime import datetime
from uuid import uuid4
from sqlalchemy import Index

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def new_id() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    api_token: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    email: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    address: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    diet: Mapped[str] = mapped_column(String(20), default="nonveg")
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    city: Mapped[str] = mapped_column(String(80), index=True)
    default_budget: Mapped[int] = mapped_column(Integer, nullable=False, default=500)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    carts: Mapped[list["Cart"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="user")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    open_hours: Mapped[str] = mapped_column(String(40), nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False)

    dishes: Mapped[list["Dish"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )
    account: Mapped["RestaurantAccount | None"] = relationship(
        back_populates="restaurant", uselist=False
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="restaurant")
    offer_participations: Mapped[list["RestaurantOfferParticipation"]] = relationship(
        back_populates="restaurant",
        cascade="all, delete-orphan",
    )



class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(12), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True, default=None)
    veg_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False)
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    price: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="dishes")



class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    status: Mapped[str] = mapped_column(
        String(20), default="active", index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="carts")

    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index(
            "uq_one_active_cart_per_user",
            "user_id",
            unique=True,
            postgresql_where=(status == "active")
        ),
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id", ondelete="CASCADE"), index=True
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id"), index=True
    )

    quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )

    cart: Mapped["Cart"] = relationship(back_populates="items")
    dish: Mapped["Dish"] = relationship()

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_dish"),
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)

    # Nullable to preserve existing orders during migration.
    restaurant_id: Mapped[str | None] = mapped_column(
        ForeignKey("restaurants.id"), nullable=True, index=True
    )

    status: Mapped[str] = mapped_column(String(30), default="PLACED", index=True)
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)

    delivery_fee: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    peak_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    surge_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delivery_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    commission_rate: Mapped[float] = mapped_column(
        Float, nullable=False, default=10.0
    )

    commission_amount: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    restaurant_earning: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    total: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_address: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="orders")
    restaurant: Mapped["Restaurant | None"] = relationship(
        back_populates="orders"
    )
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    delivery_assignment: Mapped["DeliveryAssignment | None"] = relationship(
        back_populates="order", uselist=False
    )
    
    
    offer_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("offers.id"),
        nullable=True
    )

    offer_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    offer_target: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    offer_discount: Mapped[float] = mapped_column(
        Float,
        default=0,
        nullable=False
    )
    platform_discount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    restaurant_discount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    offer: Mapped["Offer | None"] = relationship()


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    dish_name: Mapped[str] = mapped_column(String(180), nullable=False)
    unit_price: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id", ondelete="CASCADE"), index=True
    )
    cart_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delivery_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    peak_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    surge_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delivery_distance_km: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    
    
    offer_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("offers.id"),
        nullable=True
    )

    offer_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    offer_target: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    offer_discount: Mapped[float] = mapped_column(
        Float,
        default=0,
        nullable=False
    )
    platform_discount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    restaurant_discount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )


class RestaurantAccount(Base):
    __tablename__ = "restaurant_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurant: Mapped["Restaurant"] = relationship(back_populates="account")

class RestaurantAccountRecoveryRequest(Base):
    __tablename__ = "restaurant_account_recovery_requests"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    new_email: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )

    # Store the hashed password, never the plain password.
    new_password_hash: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    reason: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )

    reviewed_by: Mapped[str | None] = mapped_column(
        ForeignKey("admin_accounts.id"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DeliveryPartner(Base):
    __tablename__ = "delivery_partners"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    assignments: Mapped[list["DeliveryAssignment"]] = relationship(
        back_populates="partner"
    )


class DeliveryAssignment(Base):
    __tablename__ = "delivery_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    partner_id: Mapped[str] = mapped_column(
        ForeignKey("delivery_partners.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(30), default="ASSIGNED", nullable=False, index=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    picked_up_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    order: Mapped["Order"] = relationship(back_populates="delivery_assignment")
    partner: Mapped["DeliveryPartner"] = relationship(
        back_populates="assignments"
    )

class DeliveryEarning(Base):
    __tablename__ = "delivery_earnings"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    assignment_id: Mapped[str] = mapped_column(
        ForeignKey("delivery_assignments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    partner_id: Mapped[str] = mapped_column(
        ForeignKey("delivery_partners.id"),
        nullable=False,
        index=True,
    )

    distance_km: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )

    base_pay_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    distance_pay_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    peak_bonus_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    surge_bonus_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    incentive_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    tip_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    total_earnings_paise: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    payout_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    
class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_id
    )

    order_id: Mapped[str] = mapped_column(
        String, ForeignKey("orders.id"), nullable=False, index=True
    )

    # RAZORPAY or COD
    method: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    # CREATED, PENDING, PAID, FAILED, REFUNDED
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )

    provider: Mapped[str] = mapped_column(
        String(30), nullable=False, default="RAZORPAY"
    )

    # Always store payment amounts in paise.
    amount_paise: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR"
    )

    razorpay_order_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, unique=True
    )

    razorpay_payment_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, unique=True
    )

    signature_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    failure_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Razorpay refund information
    razorpay_refund_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        unique=True,
    )

    # NONE, PENDING, PROCESSED, FAILED
    refund_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NONE",
        server_default="NONE",
    )

    refunded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

class PaymentWebhookEvent(Base):
    __tablename__ = "payment_webhook_events"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=new_id
    )

    # Unique ID supplied by Razorpay.
    provider_event_id: Mapped[str] = mapped_column(
        String(150), nullable=False, unique=True
    )

    event_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    payload: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    

class PasswordResetOTP(Base):
    __tablename__ = "password_reset_otps"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    # customer, restaurant, or delivery
    account_type: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )

    # ID from the corresponding account table
    account_id: Mapped[str] = mapped_column(
        String(36), nullable=False, index=True
    )

    email: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    # Store HMAC hash, never the plain OTP
    otp_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    last_sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Hash of the single-use password reset token
    reset_token_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )

    reset_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class AdminAccount(Base):
    __tablename__ = "admin_accounts"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    full_name: Mapped[str] = mapped_column(
        String(160),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id
    )

    title: Mapped[str] = mapped_column(
        String(160),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # COUPON, FESTIVAL or ORDER_VALUE
    offer_category: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    # FOOD or DELIVERY
    target: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # COUPON or AUTOMATIC
    trigger_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Required for coupon offers; optional for automatic offers
    code: Mapped[str | None] = mapped_column(
        String(50),
        unique=True,
        nullable=True
    )

    # FIXED or PERCENTAGE
    discount_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    discount_value: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    max_discount: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    min_order_value: Mapped[float] = mapped_column(
        Float,
        default=0,
        nullable=False
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    usage_limit: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    usage_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

        # Customer eligibility
    eligibility_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ALL_CUSTOMERS",
    )

    per_user_limit: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Restaurant-specific promotion
    restaurant_id: Mapped[str | None] = mapped_column(
        ForeignKey("restaurants.id"),
        nullable=True,
        index=True,
    )

    # DISCOUNT or BOGO
    offer_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DISCOUNT",
    )

    buy_quantity: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    free_quantity: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Funding split (percentages must total 100)
    platform_funding_percent: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=100.0,
    )

    restaurant_funding_percent: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )

    restaurant_participation_required: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    allow_platform_only: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    # Platform budget amounts are stored in rupees
    platform_budget: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    platform_spent: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    platform_reserved: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    redemptions: Mapped[list["OfferRedemption"]] = relationship(
        back_populates="offer"
    )
    participations: Mapped[list["RestaurantOfferParticipation"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
    )
    
class OfferRedemption(Base):
    __tablename__ = "offer_redemptions"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    offer_id: Mapped[str] = mapped_column(
        ForeignKey("offers.id"),
        nullable=False,
        index=True,
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    # RESERVED, REDEEMED or RELEASED
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="RESERVED",
        index=True,
    )

    discount_amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    platform_contribution: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    restaurant_contribution: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    redeemed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    offer: Mapped["Offer"] = relationship(
        back_populates="redemptions"
    )

    __table_args__ = (
        UniqueConstraint(
            "offer_id",
            "order_id",
            name="uq_offer_redemption_order",
        ),
    )

class RestaurantOfferParticipation(Base):
    __tablename__ = "restaurant_offer_participations"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    offer_id: Mapped[str] = mapped_column(
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ACCEPTED or DECLINED
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DECLINED",
    )

    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    declined_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    offer: Mapped["Offer"] = relationship(
        back_populates="participations"
    )

    restaurant: Mapped["Restaurant"] = relationship(
        back_populates="offer_participations"
    )

    __table_args__ = (
        UniqueConstraint(
            "offer_id",
            "restaurant_id",
            name="uq_restaurant_offer_participation",
        ),
    )