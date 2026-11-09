"""Unit tests for reward domain and service layer."""

from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.domain.common import utcnow
from app.domain.customers import Customer, create_customer

# Import all models to ensure they are registered with Base.metadata
import app.domain.customers  # noqa: F401
import app.domain.dining  # noqa: F401
import app.domain.inventory  # noqa: F401
import app.domain.locations  # noqa: F401
import app.domain.menu  # noqa: F401
import app.domain.orders  # noqa: F401
import app.domain.staff  # noqa: F401

from app.domain.rewards import (
    Reward,
    RewardAccount,
    RewardLedgerEntry,
    add_ledger_entry,
    can_customer_use_reward,
    create_reward,
    create_reward_account,
    get_reward,
    get_reward_account,
    get_reward_account_by_customer,
    get_reward_balance,
    is_reward_eligible,
)
from app.services.rewards import (
    apply_reward_to_order,
    get_available_rewards,
    get_customer_eligible_rewards,
    record_order_earnings,
    validate_reward_eligibility,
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


@pytest.fixture
def customer(db: Session) -> Customer:
    """Create a test customer."""
    return create_customer(db, email="test@example.com", display_name="Test Customer")


class TestRewardAccount:
    """Test reward account domain model and functions."""

    def test_create_reward_account(self, db: Session, customer: Customer):
        """Test creating a reward account."""
        account = create_reward_account(db, customer.id)
        assert account.id is not None
        assert account.customer_id == customer.id
        assert account.points_balance == 0
        assert account.enrollment_state == "active"

    def test_create_duplicate_account_raises_error(self, db: Session, customer: Customer):
        """Test that creating a second active account raises an error."""
        create_reward_account(db, customer.id)
        with pytest.raises(ValueError, match="already has an active reward account"):
            create_reward_account(db, customer.id)

    def test_get_reward_account(self, db: Session, customer: Customer):
        """Test retrieving a reward account by ID."""
        account = create_reward_account(db, customer.id)
        retrieved = get_reward_account(db, account.id)
        assert retrieved is not None
        assert retrieved.id == account.id
        assert retrieved.customer_id == customer.id

    def test_get_reward_account_by_customer(self, db: Session, customer: Customer):
        """Test retrieving a reward account by customer ID."""
        account = create_reward_account(db, customer.id)
        retrieved = get_reward_account_by_customer(db, customer.id)
        assert retrieved is not None
        assert retrieved.id == account.id

    def test_get_reward_balance_new_account(self, db: Session, customer: Customer):
        """Test that a new account has zero balance."""
        account = create_reward_account(db, customer.id)
        balance = get_reward_balance(db, account.id)
        assert balance == 0

    def test_get_reward_balance_with_entries(self, db: Session, customer: Customer):
        """Test balance calculation from ledger entries."""
        account = create_reward_account(db, customer.id)
        add_ledger_entry(db, account.id, 100, "order_earnings", order_id="order-1")
        add_ledger_entry(db, account.id, -25, "redemption", order_id="order-2")
        balance = get_reward_balance(db, account.id)
        assert balance == 75


class TestRewardModel:
    """Test reward model and functions."""

    def test_create_reward_fixed_discount(self, db: Session):
        """Test creating a fixed discount reward."""
        reward = create_reward(
            db,
            name="$10 Off",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,  # $10.00 in minor units
            description="Get $10 off your next order",
        )
        assert reward.id is not None
        assert reward.name == "$10 Off"
        assert reward.value_type == "fixed_discount"
        assert reward.value == 1000
        assert reward.active is True

    def test_create_reward_percentage_discount(self, db: Session):
        """Test creating a percentage discount reward."""
        reward = create_reward(
            db,
            name="20% Off",
            eligibility_type="account_required",
            value_type="percentage_discount",
            value=20,  # 20%
        )
        assert reward.value_type == "percentage_discount"
        assert reward.value == 20

    def test_create_reward_with_validity_period(self, db: Session):
        """Test creating a reward with a validity period."""
        now = utcnow()
        valid_from = now + timedelta(days=1)
        valid_until = now + timedelta(days=8)

        reward = create_reward(
            db,
            name="Limited Time Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=500,
            valid_from=valid_from,
            valid_until=valid_until,
        )

        assert reward.valid_from == valid_from
        assert reward.valid_until == valid_until

    def test_get_reward(self, db: Session):
        """Test retrieving a reward by ID."""
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        retrieved = get_reward(db, reward.id)
        assert retrieved is not None
        assert retrieved.id == reward.id
        assert retrieved.name == "Test Reward"


class TestRewardEligibility:
    """Test reward eligibility checking."""

    def test_is_reward_eligible_when_active_and_in_window(self, db: Session):
        """Test that a reward is eligible when active and in validity window."""
        now = utcnow()
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=1),
        )
        assert is_reward_eligible(db, reward.id) is True

    def test_is_reward_eligible_false_when_inactive(self, db: Session):
        """Test that inactive rewards are not eligible."""
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
            active=False,
        )
        assert is_reward_eligible(db, reward.id) is False

    def test_is_reward_eligible_false_before_valid_from(self, db: Session):
        """Test that rewards are not eligible before valid_from date."""
        now = utcnow()
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
            valid_from=now + timedelta(days=1),
        )
        assert is_reward_eligible(db, reward.id) is False

    def test_is_reward_eligible_false_after_valid_until(self, db: Session):
        """Test that rewards are not eligible after valid_until date."""
        now = utcnow()
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
            valid_until=now - timedelta(days=1),
        )
        assert is_reward_eligible(db, reward.id) is False

    def test_can_customer_use_reward_any_customer(self, db: Session, customer: Customer):
        """Test that any customer can use an any_customer reward."""
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        can_use, reason = can_customer_use_reward(db, customer.id, reward.id)
        assert can_use is True
        assert reason is None

    def test_can_customer_use_reward_account_required_without_account(
        self, db: Session, customer: Customer
    ):
        """Test that a customer without an account cannot use an account_required reward."""
        reward = create_reward(
            db,
            name="Member Reward",
            eligibility_type="account_required",
            value_type="fixed_discount",
            value=1000,
        )
        can_use, reason = can_customer_use_reward(db, customer.id, reward.id)
        assert can_use is False
        assert "requires a reward account" in reason

    def test_can_customer_use_reward_account_required_with_account(
        self, db: Session, customer: Customer
    ):
        """Test that a customer with an account can use an account_required reward."""
        create_reward_account(db, customer.id)
        reward = create_reward(
            db,
            name="Member Reward",
            eligibility_type="account_required",
            value_type="fixed_discount",
            value=1000,
        )
        can_use, reason = can_customer_use_reward(db, customer.id, reward.id)
        assert can_use is True
        assert reason is None


class TestRewardLedger:
    """Test reward ledger entries."""

    def test_add_ledger_entry(self, db: Session, customer: Customer):
        """Test adding a ledger entry."""
        account = create_reward_account(db, customer.id)
        entry = add_ledger_entry(
            db,
            account.id,
            100,
            "order_earnings",
            order_id="order-1",
        )
        assert entry.id is not None
        assert entry.account_id == account.id
        assert entry.points_change == 100
        assert entry.reason == "order_earnings"

    def test_add_multiple_entries(self, db: Session, customer: Customer):
        """Test adding multiple ledger entries."""
        account = create_reward_account(db, customer.id)
        add_ledger_entry(db, account.id, 100, "order_earnings", order_id="order-1")
        add_ledger_entry(db, account.id, 50, "order_earnings", order_id="order-2")
        add_ledger_entry(db, account.id, -30, "redemption", order_id="order-3")

        balance = get_reward_balance(db, account.id)
        assert balance == 120


class TestRewardService:
    """Test reward service functions."""

    def test_validate_reward_eligibility_eligible(self, db: Session, customer: Customer):
        """Test validating an eligible reward."""
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        is_eligible, reason = validate_reward_eligibility(
            db, reward.id, customer.id, 5000
        )
        assert is_eligible is True
        assert reason is None

    def test_validate_reward_eligibility_not_found(self, db: Session, customer: Customer):
        """Test validating a non-existent reward."""
        is_eligible, reason = validate_reward_eligibility(
            db, "nonexistent", customer.id, 5000
        )
        assert is_eligible is False

    def test_apply_reward_to_order_fixed_discount(self, db: Session, customer: Customer):
        """Test applying a fixed discount reward to an order."""
        reward = create_reward(
            db,
            name="$10 Off",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        create_reward_account(db, customer.id)

        result = apply_reward_to_order(db, customer.id, reward.id, "order-1", 5000)

        assert result.success is True
        assert result.reward_id == reward.id
        assert result.discount_minor == 1000
        assert result.ledger_entry_id is not None

    def test_apply_reward_to_order_percentage_discount(self, db: Session, customer: Customer):
        """Test applying a percentage discount reward."""
        reward = create_reward(
            db,
            name="20% Off",
            eligibility_type="any_customer",
            value_type="percentage_discount",
            value=20,
        )
        create_reward_account(db, customer.id)

        result = apply_reward_to_order(db, customer.id, reward.id, "order-1", 10000)

        assert result.success is True
        assert result.discount_minor == 2000  # 20% of 10000

    def test_apply_reward_to_order_idempotency(self, db: Session, customer: Customer):
        """Test that applying the same reward twice is idempotent."""
        reward = create_reward(
            db,
            name="$10 Off",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        create_reward_account(db, customer.id)

        result1 = apply_reward_to_order(db, customer.id, reward.id, "order-1", 5000)
        result2 = apply_reward_to_order(db, customer.id, reward.id, "order-1", 5000)

        assert result1.success is True
        assert result2.success is True
        assert result1.ledger_entry_id == result2.ledger_entry_id
        assert result1.discount_minor == result2.discount_minor

    def test_apply_reward_without_customer(self, db: Session):
        """Test that applying a reward without a customer ID fails."""
        reward = create_reward(
            db,
            name="Test Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        result = apply_reward_to_order(db, None, reward.id, "order-1", 5000)
        assert result.success is False

    def test_record_order_earnings_creates_entry(self, db: Session, customer: Customer):
        """Test recording order earnings."""
        create_reward_account(db, customer.id)
        points = record_order_earnings(db, customer.id, "order-1", 10000)  # $100.00

        # 1 point per dollar = 100 points
        assert points == 100

    def test_record_order_earnings_no_account_returns_none(self, db: Session, customer: Customer):
        """Test that earnings are not recorded without a reward account."""
        points = record_order_earnings(db, customer.id, "order-1", 10000)
        assert points is None

    def test_record_order_earnings_idempotency(self, db: Session, customer: Customer):
        """Test that recording earnings for the same order is idempotent."""
        create_reward_account(db, customer.id)
        points1 = record_order_earnings(db, customer.id, "order-1", 10000)
        points2 = record_order_earnings(db, customer.id, "order-1", 10000)

        assert points1 == points2 == 100

    def test_get_available_rewards(self, db: Session):
        """Test getting all available rewards."""
        create_reward(
            db,
            name="Reward 1",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        create_reward(
            db,
            name="Reward 2",
            eligibility_type="any_customer",
            value_type="percentage_discount",
            value=10,
        )

        available = get_available_rewards(db)
        assert len(available) == 2

    def test_get_customer_eligible_rewards(self, db: Session, customer: Customer):
        """Test getting rewards a customer is eligible to use."""
        any_customer_reward = create_reward(
            db,
            name="Public Reward",
            eligibility_type="any_customer",
            value_type="fixed_discount",
            value=1000,
        )
        account_required_reward = create_reward(
            db,
            name="Member Reward",
            eligibility_type="account_required",
            value_type="fixed_discount",
            value=2000,
        )

        # Without account: only any_customer rewards
        eligible = get_customer_eligible_rewards(db, customer.id)
        assert len(eligible) == 1
        assert eligible[0]["id"] == any_customer_reward.id

        # With account: both rewards
        create_reward_account(db, customer.id)
        eligible = get_customer_eligible_rewards(db, customer.id)
        assert len(eligible) == 2
