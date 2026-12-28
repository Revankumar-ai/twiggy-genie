
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Twiggy Genie API"

    database_url: str = (
        "postgresql+psycopg://twiggy:twiggy_dev_password@localhost:5432/twiggy_genie"
    )

    # JWT authentication
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    # Demo login
    demo_mode: bool = False

    # Razorpay payment configuration
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    # Email OTP configuration
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_email: str | None = None
    smtp_password: str | None = None

    # Gmail API configuration
    gmail_client_id: str | None = None
    gmail_client_secret: str | None = None
    gmail_refresh_token: str | None = None
    gmail_sender_email: str | None = None

    # OTP security configuration
    otp_secret_key: str
    otp_expire_minutes: int = 5
    otp_resend_seconds: int = 60
    otp_max_attempts: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_file_encoding="utf-8",
    )


settings = Settings()
