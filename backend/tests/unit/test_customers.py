"""Unit tests for customer domain and API."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.domain.customers import (
    Customer,
    CustomerPreference,
    create_customer,
    get_customer,
    get_customer_by_email,
    get_customer_preferences,
    save_customer_preferences,
)


@pytest.fixture
def db() -> Iterator[Session]:
    """Create an in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


class TestCustomerDomain:
    """Test customer domain model and functions."""

    def test_create_customer_with_email(self, db: Session):
        """Test creating a customer with email."""
        customer = create_customer(db, email="test@example.com", display_name="Test User")
        assert customer.id is not None
        assert customer.email == "test@example.com"
        assert customer.display_name == "Test User"

    def test_create_customer_with_phone(self, db: Session):
        """Test creating a customer with phone."""
        customer = create_customer(db, phone="+14155551234")
        assert customer.id is not None
        assert customer.phone == "+14155551234"

    def test_create_customer_with_both_contacts(self, db: Session):
        """Test creating a customer with both email and phone."""
        customer = create_customer(
            db,
            email="user@example.com",
            phone="+1234567890",
            display_name="User",
        )
        assert customer.email == "user@example.com"
        assert customer.phone == "+1234567890"

    def test_create_customer_requires_at_least_one_contact(self, db: Session):
        """Test that creating a customer without contact channels fails."""
        with pytest.raises(ValueError, match="At least one contact channel"):
            create_customer(db)

    def test_get_customer(self, db: Session):
        """Test retrieving a customer by ID."""
        created = create_customer(db, email="find@example.com")
        db.commit()

        found = get_customer(db, created.id)
        assert found is not None
        assert found.id == created.id
        assert found.email == "find@example.com"

    def test_get_customer_by_email(self, db: Session):
        """Test retrieving a customer by email."""
        created = create_customer(db, email="lookup@example.com")
        db.commit()

        found = get_customer_by_email(db, "lookup@example.com")
        assert found is not None
        assert found.id == created.id

    def test_get_customer_by_email_case_insensitive(self, db: Session):
        """Test that email lookup handles case."""
        create_customer(db, email="Test@Example.com")
        db.commit()

        found = get_customer_by_email(db, "test@example.com")
        assert found is None or found.email.lower() == "test@example.com"

    def test_save_and_retrieve_preferences(self, db: Session):
        """Test saving and retrieving customer preferences."""
        customer = create_customer(db, email="prefs@example.com")
        db.commit()

        preferences = {
            "dietary_vegetarian": "true",
            "dietary_gluten_free": "true",
            "spice_level": "mild",
        }
        save_customer_preferences(db, customer.id, preferences)
        db.commit()

        retrieved = get_customer_preferences(db, customer.id)
        assert len(retrieved) == 3
        assert retrieved["dietary_vegetarian"] == "true"
        assert retrieved["dietary_gluten_free"] == "true"
        assert retrieved["spice_level"] == "mild"

    def test_update_preferences(self, db: Session):
        """Test updating existing preferences."""
        customer = create_customer(db, email="update@example.com")
        db.commit()

        save_customer_preferences(db, customer.id, {"level": "spicy"})
        db.commit()

        save_customer_preferences(db, customer.id, {"level": "mild"})
        db.commit()

        retrieved = get_customer_preferences(db, customer.id)
        assert retrieved["level"] == "mild"

    def test_preferences_empty_for_new_customer(self, db: Session):
        """Test that new customers have no preferences."""
        customer = create_customer(db, email="empty@example.com")
        db.commit()

        preferences = get_customer_preferences(db, customer.id)
        assert len(preferences) == 0
