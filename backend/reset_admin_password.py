
from getpass import getpass

from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.models import AdminAccount


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


def reset_admin_password():
    db = SessionLocal()

    try:
        print("\n===== Reset Admin Password =====")

        email = input("Enter your registered admin email: ").strip().lower()

        admin = db.query(AdminAccount).filter(
            AdminAccount.email == email
        ).first()

        if not admin:
            print("Admin account not found.")
            return

        password = getpass("Enter new password: ")
        confirm_password = getpass("Confirm new password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            return

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if len(password.encode("utf-8")) > 72:
            print("Password is too long. Maximum 72 bytes.")
            return

        admin.password_hash = pwd_context.hash(password)
        db.commit()

        print("\nAdmin password updated successfully!")

    except Exception as error:
        db.rollback()
        print("Password reset failed:", error)

    finally:
        db.close()


if __name__ == "__main__":
    reset_admin_password()
