
from getpass import getpass

from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.models import AdminAccount


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


def create_admin():
    db = SessionLocal()

    try:
        print("\n===== Twiggy Genie Admin Setup =====")

        email = input("Enter admin email: ").strip().lower()
        full_name = input("Enter admin name: ").strip()

        if not email or not full_name:
            print("Email and name are required.")
            return

        existing_admin = db.query(AdminAccount).filter(
            AdminAccount.email == email
        ).first()

        if existing_admin:
            print("An admin account with this email already exists.")
            return

        password = getpass("Create admin password: ")
        confirm_password = getpass("Confirm admin password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            return

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if len(password.encode("utf-8")) > 72:
            print("Password is too long. Use at most 72 bytes.")
            return

        admin = AdminAccount(
            email=email,
            full_name=full_name,
            password_hash=pwd_context.hash(password),
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")
        print(f"Admin email: {email}")

    except Exception as error:
        db.rollback()
        print("Could not create admin account:", error)

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
