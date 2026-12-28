
import base64
from email.message import EmailMessage

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

from app.config import settings


def send_otp_email(to_email: str, otp: str):
    required_settings = [
        settings.gmail_client_id,
        settings.gmail_client_secret,
        settings.gmail_refresh_token,
        settings.gmail_sender_email,
    ]

    if not all(required_settings):
        raise RuntimeError("Gmail API configuration is missing")

    try:
        credentials = Credentials(
            token=None,
            refresh_token=settings.gmail_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.gmail_client_id,
            client_secret=settings.gmail_client_secret,
            scopes=["https://www.googleapis.com/auth/gmail.send"],
        )

        credentials.refresh(Request())

        service = build(
            "gmail",
            "v1",
            credentials=credentials,
            cache_discovery=False,
        )

        message = EmailMessage()
        message["Subject"] = "Twiggy Genie - Password Reset OTP"
        message["From"] = f"Twiggy Genie <{settings.gmail_sender_email}>"
        message["To"] = to_email

        message.set_content(
            f"""
Hello,

We received a request to reset your Twiggy Genie account password.

Your verification code is:

{otp}

This OTP expires in {settings.otp_expire_minutes} minutes.

If you did not request this password reset, please ignore this email.

Do not share this OTP with anyone.

Regards,
Twiggy Genie Team
"""
        )

        encoded_message = base64.urlsafe_b64encode(
            message.as_bytes()
        ).decode()

        service.users().messages().send(
            userId="me",
            body={"raw": encoded_message},
        ).execute()

        return True

    except Exception as exc:
        raise RuntimeError("Unable to send OTP email through Gmail API") from exc
