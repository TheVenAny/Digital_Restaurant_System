from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.base import Base
from app.domain.common import generate_opaque_id, utcnow


class Customer(Base):
    """
    Represents an optional customer account.
    
    Customers can have an account to save preferences, view order history,
    and participate in rewards programs. Guest ordering remains available
    and does not require an account.
    """

    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class CustomerPreference(Base):
    """
    Stores optional customer dietary preferences and other saved settings.
    
    Preference matching is informational and never an allergen-safety guarantee.
    Customers explicitly save these; they do not auto-populate from orders.
    """

    __tablename__ = "customer_preferences"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )
    preference_key: Mapped[str] = mapped_column(String(255), nullable=False)
    preference_value: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class NotificationPreference(Base):
    """
    Tracks customer notification channel preferences and consent status.
    
    Customers can opt into or out of email and SMS notifications.
    The order tracker remains available regardless of notification choice.
    """

    __tablename__ = "notification_preferences"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)  # "email" or "text"
    verified_destination: Mapped[str] = mapped_column(String(255), nullable=False)
    consent_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )  # "pending", "consented", "revoked"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


def create_customer(
    db: Session,
    email: str | None = None,
    phone: str | None = None,
    display_name: str | None = None,
) -> Customer:
    """
    Create a new customer account.
    
    At least one contact channel (email or phone) is required.
    """
    if not email and not phone:
        raise ValueError("At least one contact channel (email or phone) is required")

    customer = Customer(
        id=generate_opaque_id(),
        email=email,
        phone=phone,
        display_name=display_name,
    )
    db.add(customer)
    db.flush()
    return customer


def get_customer(db: Session, customer_id: str) -> Customer | None:
    """Retrieve a customer by ID."""
    return db.query(Customer).filter(Customer.id == customer_id).first()


def get_customer_by_email(db: Session, email: str) -> Customer | None:
    """Retrieve a customer by email address."""
    if not email:
        return None
    return db.query(Customer).filter(Customer.email == email.lower()).first()


def save_customer_preferences(
    db: Session, customer_id: str, preferences: dict[str, str]
) -> None:
    """
    Save or update customer dietary preferences.
    
    Preference matching is informational and never guarantees allergen safety.
    """
    for key, value in preferences.items():
        existing = db.query(CustomerPreference).filter(
            CustomerPreference.customer_id == customer_id,
            CustomerPreference.preference_key == key,
        ).first()

        if existing:
            existing.preference_value = value
            existing.updated_at = utcnow()
        else:
            preference = CustomerPreference(
                id=generate_opaque_id(),
                customer_id=customer_id,
                preference_key=key,
                preference_value=value,
            )
            db.add(preference)

    db.flush()


def get_customer_preferences(db: Session, customer_id: str) -> dict[str, str]:
    """Retrieve all saved preferences for a customer."""
    preferences = db.query(CustomerPreference).filter(
        CustomerPreference.customer_id == customer_id
    ).all()

    return {pref.preference_key: pref.preference_value for pref in preferences}


__all__ = [
    "Customer",
    "CustomerPreference",
    "NotificationPreference",
    "create_customer",
    "get_customer",
    "get_customer_by_email",
    "get_customer_preferences",
    "save_customer_preferences",
]
