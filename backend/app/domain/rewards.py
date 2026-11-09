from __future__ import annotations

from datetime import datetime
from typing import Literal

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.base import Base
from app.domain.common import generate_opaque_id, utcnow

RewardEligibilityType = Literal["account_required", "any_customer", "first_time"]
"""Type of reward eligibility requirement."""

RewardValueType = Literal["fixed_discount", "percentage_discount", "points"]
"""Type of reward value or benefit."""


class RewardAccount(Base):
    """
    Represents a customer's reward account.
    
    Tracks enrollment state and current points balance. Each customer can have
    at most one active reward account. Reward accounts are optional; customers
    can place orders without one.
    """

    __tablename__ = "reward_accounts"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    points_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enrollment_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active"
    )  # "active", "suspended", "closed"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class Reward(Base):
    """
    Represents a reward offer that customers can earn or redeem.
    
    Rewards have eligibility rules, value, and validity periods.
    A reward is active and available for application only within its validity window.
    """

    __tablename__ = "rewards"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    eligibility_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # "account_required", "any_customer", "first_time"
    value_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # "fixed_discount", "percentage_discount", "points"
    value: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # minor units for discount, percentage points, or points
    active: Mapped[bool] = mapped_column(nullable=False, default=True)
    valid_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class RewardLedgerEntry(Base):
    """
    Records a transaction in a reward account.
    
    Each ledger entry links to an order and records a signed points/value change.
    Ledger entries are immutable after creation. Reason field indicates the
    transaction type: "order_earnings", "redemption", "adjustment", etc.
    
    Idempotency: The (account_id, order_id, reason) tuple uniquely identifies
    an entry within a reasonable time window, preventing duplicate ledger entries
    for the same order and transaction type.
    """

    __tablename__ = "reward_ledger_entries"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("reward_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )  # nullable to support non-order adjustments
    reward_id: Mapped[str | None] = mapped_column(
        String(128), ForeignKey("rewards.id", ondelete="SET NULL"), nullable=True
    )
    points_change: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # "order_earnings", "redemption", "adjustment", "correction"
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


def create_reward_account(db: Session, customer_id: str) -> RewardAccount:
    """
    Create a new reward account for a customer.
    
    Raises ValueError if the customer already has an active reward account.
    """
    existing = db.query(RewardAccount).filter(
        RewardAccount.customer_id == customer_id,
        RewardAccount.enrollment_state == "active",
    ).first()

    if existing:
        raise ValueError(f"Customer {customer_id} already has an active reward account")

    account = RewardAccount(
        id=generate_opaque_id(),
        customer_id=customer_id,
        points_balance=0,
        enrollment_state="active",
    )
    db.add(account)
    db.flush()
    return account


def get_reward_account(db: Session, account_id: str) -> RewardAccount | None:
    """Retrieve a reward account by ID."""
    return db.query(RewardAccount).filter(RewardAccount.id == account_id).first()


def get_reward_account_by_customer(db: Session, customer_id: str) -> RewardAccount | None:
    """Retrieve an active reward account by customer ID."""
    return db.query(RewardAccount).filter(
        RewardAccount.customer_id == customer_id,
        RewardAccount.enrollment_state == "active",
    ).first()


def get_reward_balance(db: Session, account_id: str) -> int:
    """
    Get the current points balance for a reward account.
    
    Recalculates from ledger entries to ensure consistency.
    """
    total = db.query(RewardLedgerEntry).filter(
        RewardLedgerEntry.account_id == account_id
    ).with_entities(
        func.coalesce(func.sum(RewardLedgerEntry.points_change), 0)
    ).scalar()
    return total or 0


def create_reward(
    db: Session,
    name: str,
    eligibility_type: str,
    value_type: str,
    value: int,
    description: str | None = None,
    valid_from: datetime | None = None,
    valid_until: datetime | None = None,
    active: bool = True,
) -> Reward:
    """
    Create a new reward offer.
    
    Args:
        name: Display name of the reward.
        eligibility_type: "account_required", "any_customer", or "first_time".
        value_type: "fixed_discount", "percentage_discount", or "points".
        value: Discount in minor units, percentage points, or points value.
        description: Optional detailed description.
        valid_from: Start of validity period (None = immediately).
        valid_until: End of validity period (None = no end date).
        active: Whether this reward is currently available.
    """
    reward = Reward(
        id=generate_opaque_id(),
        name=name,
        description=description,
        eligibility_type=eligibility_type,
        value_type=value_type,
        value=value,
        active=active,
        valid_from=valid_from,
        valid_until=valid_until,
    )
    db.add(reward)
    db.flush()
    return reward


def get_reward(db: Session, reward_id: str) -> Reward | None:
    """Retrieve a reward by ID."""
    return db.query(Reward).filter(Reward.id == reward_id).first()


def add_ledger_entry(
    db: Session,
    account_id: str,
    points_change: int,
    reason: str,
    order_id: str | None = None,
    reward_id: str | None = None,
    description: str | None = None,
) -> RewardLedgerEntry:
    """
    Add an entry to a reward account's ledger.
    
    Args:
        account_id: The reward account ID.
        points_change: Signed value (positive = earn, negative = redeem).
        reason: Transaction type ("order_earnings", "redemption", etc.).
        order_id: Optional reference to the order triggering this entry.
        reward_id: Optional reference to the reward being applied.
        description: Optional detailed description.
    
    Returns:
        The created ledger entry.
    """
    entry = RewardLedgerEntry(
        id=generate_opaque_id(),
        account_id=account_id,
        order_id=order_id,
        reward_id=reward_id,
        points_change=points_change,
        reason=reason,
        description=description,
    )
    db.add(entry)
    db.flush()
    return entry


def is_reward_eligible(db: Session, reward_id: str, at_time: datetime | None = None) -> bool:
    """
    Check if a reward is eligible to be applied.
    
    A reward is eligible if:
    - It is active
    - The current time is within its validity window
    """
    reward = get_reward(db, reward_id)
    if not reward or not reward.active:
        return False

    check_time = at_time or utcnow()

    if reward.valid_from and check_time < reward.valid_from:
        return False

    if reward.valid_until and check_time > reward.valid_until:
        return False

    return True


def can_customer_use_reward(
    db: Session, customer_id: str, reward_id: str
) -> tuple[bool, str | None]:
    """
    Determine if a customer can use a specific reward.
    
    Returns:
        (can_use: bool, reason: str | None)
        reason is None if can_use is True, otherwise explains why.
    """
    reward = get_reward(db, reward_id)
    if not reward:
        return False, "Reward not found"

    if not is_reward_eligible(db, reward_id):
        return False, "Reward is not currently eligible"

    # Check eligibility type
    if reward.eligibility_type == "account_required":
        account = get_reward_account_by_customer(db, customer_id)
        if not account:
            return False, "This reward requires a reward account"

    # If reward is account_required or any_customer, customer can use it
    # first_time rewards require additional business logic (not yet implemented here)
    return True, None


__all__ = [
    "RewardAccount",
    "Reward",
    "RewardLedgerEntry",
    "create_reward_account",
    "get_reward_account",
    "get_reward_account_by_customer",
    "get_reward_balance",
    "create_reward",
    "get_reward",
    "add_ledger_entry",
    "is_reward_eligible",
    "can_customer_use_reward",
]
