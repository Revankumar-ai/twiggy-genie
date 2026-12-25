
from app.database import Base, test_engine
from app.models import models

def create_test_tables():
    print("Creating tables in twiggy_genie_test...")

    Base.metadata.create_all(bind=test_engine)

    print("Test database tables created successfully!")

if __name__ == "__main__":
    create_test_tables()
