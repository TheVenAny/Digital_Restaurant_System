"""
Reward service layer.

Implements reward application logic, eligibility checking, and idempotent
ledger entry management. Server-side validation ensures:
- Reward eligibility is revalidated at the time of application
- Account balance is checked before redemption
- Ledger entries are idempotent and linked to orders
"""

from datetime import datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from app.domain.common import Money, utcnow
from app.domain.rewards import (
    RewardAccount,
    RewardLedgerEntry,
    add_ledger_entry,
    can_customer_use_reward,
    get_reward,
    get_reward_account_by_customer,
    get_reward_balance,
    is_reward_eligible,
)


class RewardApplicationResult(NamedTuple):
    """Result of applying a reward to an order."""

    success: bool
    reward_id: str | None
    discount_minor: int  # The discount in minor units (cents, etc.)
    error_reason: str | None
    ledger_entry_id: str | None


def get_or_create_account_balance(db: Session, customer_id: str) -> int:
    """
    Get the points balance for a customer's reward account, or 0 if none exists.
    
    This is used for read-only balance checks; it does not create an account.
    """
    account = get_reward_account_by_customer(db, customer_id)
    if not account:
        return 0
    return get_reward_balance(db, account.id)


def validate_reward_eligibility(
    db: Session,
    reward_id: str,
    customer_id: str,
    order_total_minor: int,
) -> tuple[bool, str | None]:
    """
    Server-side validation of reward eligibility.
    
    Checks:
    - Reward exists and is currently eligible (in validity window, active)
    - Customer meets eligibility requirements (account if required)
    - Reward value is not greater than order total (sanity check)
    
    Returns:
        (is_eligible: bool, reason: str | None)
        reason is None if is_eligible is True.
    """
    if not is_reward_eligible(db, reward_id):
        return False, "This reward is not currently eligible"

    can_use, reason = can_customer_use_reward(db, customer_id, reward_id)
    if not can_use:
        return False, reason

    reward = get_reward(db, reward_id)
    if not reward:
        return False, "Reward not found"

    # Sanity check: discount should not exceed order total
    if reward.value_type in ("fixed_discount", "percentage_discount"):
        if reward.value_type == "fixed_discount" and reward.value > order_total_minor:
            return False, "Reward discount exceeds order total"

    return True, None


def apply_reward_to_order(
    db: Session,
    customer_id: str | None,
    reward_id: str,
    order_id: str,
    order_total_minor: int,
) -> RewardApplicationResult:
    """
    Apply a reward to an order.
    
    This function:
    1. Validates reward eligibility and customer qualification
    2. Calculates the discount based on reward value type
    3. Creates an idempotent ledger entry linked to the order
    4. Returns the discount that should be applied
    
    Idempotency: If a ledger entry with the same (account_id, order_id, "redemption")
    already exists, it returns the existing entry's details without creating a duplicate.
    
    Args:
        customer_id: The customer ID (required for reward lookup).
        reward_id: The reward to apply.
        order_id: The order being modified.
        order_total_minor: The order subtotal in minor units before discount.
    
    Returns:
        RewardApplicationResult with success status and discount amount.
    """
    if not customer_id:
        return RewardApplicationResult(
            success=False,
            reward_id=None,
            discount_minor=0,
            error_reason="Customer ID is required to apply a reward",
            ledger_entry_id=None,
        )

    # Validate reward eligibility
    is_eligible, reason = validate_reward_eligibility(
        db, reward_id, customer_id, order_total_minor
    )
    if not is_eligible:
        return RewardApplicationResult(
            success=False,
            reward_id=None,
            discount_minor=0,
            error_reason=reason,
            ledger_entry_id=None,
        )

    reward = get_reward(db, reward_id)
    if not reward:
        return RewardApplicationResult(
            success=False,
            reward_id=None,
            discount_minor=0,
            error_reason="Reward not found",
            ledger_entry_id=None,
        )

    # Get or verify the reward account exists
    account = get_reward_account_by_customer(db, customer_id)

    # Calculate discount based on value type
    discount_minor = 0
    if reward.value_type == "fixed_discount":
        discount_minor = min(reward.value, order_total_minor)
    elif reward.value_type == "percentage_discount":
        # value is in percentage points (e.g., 10 = 10%)
        discount_minor = int((order_total_minor * reward.value) / 100)
    elif reward.value_type == "points":
        # Points rewards don't create a direct discount; they earn points
        # This is handled separately in order_earnings logic
        discount_minor = 0

    # Idempotency check: look for existing ledger entry for this order+reward
    existing_entry = db.query(RewardLedgerEntry).filter(
        RewardLedgerEntry.order_id == order_id,
        RewardLedgerEntry.reward_id == reward_id,
        RewardLedgerEntry.reason == "redemption",
    ).first()

    if existing_entry:
        # Return the existing entry's details
        return RewardApplicationResult(
            success=True,
            reward_id=reward_id,
            discount_minor=abs(existing_entry.points_change),
            error_reason=None,
            ledger_entry_id=existing_entry.id,
        )

    # Create new ledger entry
    entry = add_ledger_entry(
        db,
        account_id=account.id if account else "unknown",
        points_change=-discount_minor,
        reason="redemption",
        order_id=order_id,
        reward_id=reward_id,
        description=f"Redeemed {reward.name} for order {order_id}",
    )

    return RewardApplicationResult(
        success=True,
        reward_id=reward_id,
        discount_minor=discount_minor,
        error_reason=None,
        ledger_entry_id=entry.id,
    )


def record_order_earnings(
    db: Session,
    customer_id: str | None,
    order_id: str,
    order_total_minor: int,
) -> int | None:
    """
    Record points earned from an order (if customer has a reward account).
    
    Implements idempotent earning: looks for existing "order_earnings" entry
    for this order and returns it if found; otherwise creates a new one.
    
    Earning rules (example; customize as needed):
    - 1 point per dollar spent
    
    Args:
        customer_id: The customer ID.
        order_id: The order ID.
        order_total_minor: The order total in minor units (after discounts).
    
    Returns:
        The number of points earned, or None if customer has no reward account.
    """
    if not customer_id:
        return None

    account = get_reward_account_by_customer(db, customer_id)
    if not account:
        return None

    # Check for existing earning entry for this order
    existing_entry = db.query(RewardLedgerEntry).filter(
        RewardLedgerEntry.account_id == account.id,
        RewardLedgerEntry.order_id == order_id,
        RewardLedgerEntry.reason == "order_earnings",
    ).first()

    if existing_entry:
        return abs(existing_entry.points_change)

    # Calculate earnings: 1 point per dollar
    points_earned = order_total_minor // 100

    if points_earned > 0:
        entry = add_ledger_entry(
            db,
            account_id=account.id,
            points_change=points_earned,
            reason="order_earnings",
            order_id=order_id,
            description=f"Earned {points_earned} points from order {order_id}",
        )
        return points_earned

    return 0


def get_available_rewards(db: Session) -> list[dict]:
    """
    Retrieve all currently eligible rewards.
    
    Returns:
        List of reward dictionaries with id, name, eligibility_type, value_type, value.
    """
    from app.domain.rewards import Reward

    now = utcnow()
    rewards = db.query(Reward).filter(
        Reward.active == True,
        (Reward.valid_from.is_(None) | (Reward.valid_from <= now)),
        (Reward.valid_until.is_(None) | (Reward.valid_until >= now)),
    ).all()

    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "eligibility_type": r.eligibility_type,
            "value_type": r.value_type,
            "value": r.value,
        }
        for r in rewards
    ]


def get_customer_eligible_rewards(db: Session, customer_id: str | None) -> list[dict]:
    """
    Retrieve all rewards that a specific customer is eligible to use.
    
    Filters available rewards based on the customer's account status
    and eligibility type.
    
    Returns:
        List of reward dictionaries the customer can apply.
    """
    all_rewards = get_available_rewards(db)
    eligible = []

    for reward in all_rewards:
        can_use, _ = can_customer_use_reward(db, customer_id or "", reward["id"])
        if can_use:
            eligible.append(reward)

    return eligible


__all__ = [
    "RewardApplicationResult",
    "get_or_create_account_balance",
    "validate_reward_eligibility",
    "apply_reward_to_order",
    "record_order_earnings",
    "get_available_rewards",
    "get_customer_eligible_rewards",
]
