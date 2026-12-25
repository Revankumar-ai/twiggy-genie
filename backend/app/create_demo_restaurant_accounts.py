
import csv
import re
import secrets
from pathlib import Path

import bcrypt
from sqlalchemy.orm import Session

from app.database import engine
from app.models.models import Restaurant, RestaurantAccount


OUTPUT_FILE = Path(__file__).parent / "demo_restaurant_credentials.csv"


def make_email(restaurant):
    name = re.sub(
        r"[^a-z0-9]+",
        "",
        restaurant.name.lower()
    ) or "restaurant"

    # Restaurant ID suffix makes the email unique.
    suffix = re.sub(r"[^a-zA-Z0-9]", "", str(restaurant.id))[-8:]

    return f"{name}.{suffix}@twiggy.demo"


def generate_password():
    return secrets.token_urlsafe(16)


def create_demo_accounts():
    created = 0
    skipped = 0
    credentials = []

    with Session(engine) as db:
        restaurants = db.query(Restaurant).order_by(
            Restaurant.name
        ).all()

        print(f"Found {len(restaurants)} restaurants.")

        for restaurant in restaurants:
            existing = db.query(RestaurantAccount).filter(
                RestaurantAccount.restaurant_id == restaurant.id
            ).first()

            if existing:
                skipped += 1
                continue

            email = make_email(restaurant)

            # Avoid an email collision with another account.
            if db.query(RestaurantAccount).filter(
                RestaurantAccount.email == email
            ).first():
                email = (
                    f"{restaurant.id}@twiggy.demo"
                )

            password = generate_password()

            password_hash = bcrypt.hashpw(
                password.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            account = RestaurantAccount(
                restaurant_id=restaurant.id,
                email=email,
                password_hash=password_hash,
                full_name=f"Demo Owner - {restaurant.name}",
                is_active=True
            )

            db.add(account)

            credentials.append({
                "restaurant_id": str(restaurant.id),
                "restaurant_name": restaurant.name,
                "email": email,
                "password": password
            })

            created += 1

        db.commit()

    # Save credentials only for accounts created in this run.
    if credentials:
        write_header = not OUTPUT_FILE.exists()

        with open(
            OUTPUT_FILE,
            "a",
            newline="",
            encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "restaurant_id",
                    "restaurant_name",
                    "email",
                    "password"
                ]
            )

            if write_header:
                writer.writeheader()

            writer.writerows(credentials)

    print("\nDemo account generation complete.")
    print(f"Created: {created}")
    print(f"Already had accounts: {skipped}")
    print(f"Credentials file: {OUTPUT_FILE}")


if __name__ == "__main__":
    create_demo_accounts()
