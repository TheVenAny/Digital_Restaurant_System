"""Provision the customer account used by local acceptance testing."""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.config import get_database_url
from app.db.session import SessionLocal
from app.domain.customers import Customer

ACCEPTANCE_CUSTOMER_ID = "acceptance-customer"


def provision_acceptance_customer(session: Session) -> Customer:
    """Create the local acceptance customer if it does not already exist."""
    customer = session.get(Customer, ACCEPTANCE_CUSTOMER_ID)
    if customer is None:
        customer = Customer(
            id=ACCEPTANCE_CUSTOMER_ID,
            email="acceptance-customer@local.test",
            display_name="Acceptance Customer",
        )
        session.add(customer)
        session.flush()
    return customer


def main() -> None:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env not in {"development", "test"}:
        raise RuntimeError(
            "Local acceptance customer provisioning is disabled outside development and test."
        )
    engine = create_engine(get_database_url(), future=True)
    with SessionLocal(bind=engine) as session:
        customer = provision_acceptance_customer(session)
        session.commit()
    print(f"Provisioned local acceptance customer: {customer.id}")


if __name__ == "__main__":
    main()
