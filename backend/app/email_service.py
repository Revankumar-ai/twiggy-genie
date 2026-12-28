
import smtplib
from email.message import EmailMessage

from app.config import settings


def send_otp_email(to_email: str, otp: str):
    if not settings.smtp_email or not settings.smtp_password:
        raise RuntimeError("SMTP email configuration is missing")

    message = EmailMessage()

    message["Subject"] = "Twiggy Genie - Password Reset OTP"
    message["From"] = f"Twiggy Genie <{settings.smtp_email}>"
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

    try:
        with smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=15
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(
                settings.smtp_email,
                settings.smtp_password
            )

            server.send_message(message)

    except Exception as exc:
        raise RuntimeError("Unable to send OTP email") from exc

    return True
