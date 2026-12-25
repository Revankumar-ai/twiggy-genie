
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

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_file_encoding="utf-8",
    )


settings = Settings()
