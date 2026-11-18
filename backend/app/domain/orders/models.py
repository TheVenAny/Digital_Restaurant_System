from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Sequence

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.common import Money, generate_opaque_id, utcnow

OrderStatus = Literal[
    "pending_payment",
    "accepted",
    "preparing",
    "ready_for_pickup",
    "out_for_delivery",
    "fulfilled",
    "cancelled",
]

FulfillmentMethod = Literal["pickup", "delivery", "dine_in"]

PaymentStatus = Literal[
    "requires_action",
    "authorized",
    "paid",
    "failed",
    "refunded",
    "partially_refunded",
]

MEAL_PREP_STEPS: tuple[str, ...] = (
    "Gathering ingredients",
    "Preparing meal",
    "Finishing up",
    "Packaging meal",
)


def _normalize_currency(currency: str | None, *, default: str = "USD") -> str:
    code = (currency or default).upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError("Currency code must be a valid ISO 4217 code.")
    return Money._normalize_currency(code)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_payment','accepted','preparing','ready_for_pickup','out_for_delivery','fulfilled','cancelled')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "fulfillment_method IN ('pickup','delivery','dine_in')",
            name="ck_orders_fulfillment_method",
        ),
        CheckConstraint(
            "location_id IS NOT NULL AND length(trim(location_id)) > 0",
            name="ck_orders_location_present",
        ),
        CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_orders_currency_format",
        ),
        CheckConstraint("subtotal_minor >= 0", name="ck_orders_subtotal_nonnegative"),
        CheckConstraint("discount_minor >= 0", name="ck_orders_discount_nonnegative"),
        CheckConstraint("tax_minor >= 0", name="ck_orders_tax_nonnegative"),
        CheckConstraint("fees_minor >= 0", name="ck_orders_fees_nonnegative"),
        CheckConstraint("tip_minor >= 0", name="ck_orders_tip_nonnegative"),
        CheckConstraint("total_minor >= 0", name="ck_orders_total_nonnegative"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    customer_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    guest_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="web")
    location_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fulfillment_method: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pickup"
    )
    table_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    requested_fulfillment_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    confirmed_fulfillment_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_payment"
    )
    subtotal_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    discount_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tax_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fees_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tip_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    estimate_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )
    status_updates: Mapped[list["OrderStatusUpdate"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        customer_id: str | None = None,
        guest_reference: str | None = None,
        source: str = "web",
        location_id: str | None = None,
        fulfillment_method: str = "pickup",
        table_id: str | None = None,
        requested_fulfillment_at: datetime | None = None,
        confirmed_fulfillment_at: datetime | None = None,
        delivery_address: str | None = None,
        status: str = "pending_payment",
        subtotal_minor: int = 0,
        discount_minor: int = 0,
        tax_minor: int = 0,
        fees_minor: int = 0,
        tip_minor: int = 0,
        total_minor: int = 0,
        currency: str | None = None,
        estimate_minutes: int | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        items: Sequence["OrderItem"] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("ord_")
        self.customer_id = customer_id
        self.guest_reference = guest_reference
        self.source = source
        self.location_id = str(location_id or "").strip()
        self.fulfillment_method = fulfillment_method
        self.table_id = table_id
        self.requested_fulfillment_at = requested_fulfillment_at
        self.confirmed_fulfillment_at = confirmed_fulfillment_at
        self.delivery_address = delivery_address
        self.status = status
        self.subtotal_minor = int(subtotal_minor)
        self.discount_minor = int(discount_minor)
        self.tax_minor = int(tax_minor)
        self.fees_minor = int(fees_minor)
        self.tip_minor = int(tip_minor)
        self.total_minor = int(total_minor)
        self.currency = _normalize_currency(currency)
        self.estimate_minutes = estimate_minutes
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        self.items = list(items) if items is not None else []
        for item in self.items:
            item.order = self
        self.validate()

    def validate(self) -> None:
        if not self.location_id:
            raise ValueError("Order must reference a single fulfillment location.")
        if not self.items:
            raise ValueError("Order must include one or more items.")
        for item in self.items:
            if item.quantity <= 0:
                raise ValueError("Order item quantity must be greater than zero.")
            if not item.menu_item_id:
                raise ValueError("Each order item must reference a menu item.")
        if self.fulfillment_method not in {"pickup", "delivery", "dine_in"}:
            raise ValueError("Unknown order fulfillment method.")
        if self.subtotal_minor < 0 or self.total_minor < 0:
            raise ValueError("Order totals must be non-negative minor-unit values.")

    def add_item(self, item: "OrderItem") -> None:
        item.order = self
        self.items.append(item)
        self.validate()


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint("item_price_minor >= 0", name="ck_order_items_price_nonnegative"),
        CheckConstraint("line_total_minor >= 0", name="ck_order_items_line_total_nonnegative"),
        CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_order_items_currency_format",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    menu_item_id: Mapped[str] = mapped_column(String(128), nullable=False)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    item_price_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    selected_options: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    line_total_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    ingredient_use_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    order: Mapped[Order] = relationship(back_populates="items")
    prep_steps: Mapped[list["MealPrepStep"]] = relationship(
        back_populates="order_item",
        cascade="all, delete-orphan",
        order_by="MealPrepStep.sequence",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        order_id: str | None = None,
        order: Order | None = None,
        menu_item_id: str | None = None,
        item_name: str | None = None,
        item_price_minor: int = 0,
        quantity: int = 1,
        selected_options: Sequence[dict[str, Any]] | None = None,
        notes: str | None = None,
        line_total_minor: int | None = None,
        currency: str | None = None,
        ingredient_use_snapshot: Sequence[dict[str, Any]] | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("oli_")
        self.order_id = order_id or (order.id if order is not None else None)
        self.menu_item_id = str(menu_item_id or "").strip()
        self.item_name = (item_name or "").strip()
        self.item_price_minor = int(item_price_minor)
        self.quantity = int(quantity)
        self.selected_options = list(selected_options) if selected_options is not None else []
        self.notes = notes
        self.line_total_minor = int(line_total_minor if line_total_minor is not None else self.item_price_minor * self.quantity)
        self.currency = _normalize_currency(currency)
        self.ingredient_use_snapshot = (
            list(ingredient_use_snapshot) if ingredient_use_snapshot is not None else []
        )
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        if order is not None:
            self.order = order
        self.validate()

    def validate(self) -> None:
        if not self.menu_item_id:
            raise ValueError("Order item must reference a menu item.")
        if not self.item_name:
            raise ValueError("Order item snapshot requires an item name.")
        if self.quantity <= 0:
            raise ValueError("Order item quantity must be positive.")
        if self.item_price_minor < 0 or self.line_total_minor < 0:
            raise ValueError("Item prices must be non-negative minor-unit values.")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requires_action','authorized','paid','failed','refunded','partially_refunded')",
            name="ck_payments_status",
        ),
        CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_payments_currency_format",
        ),
        CheckConstraint("amount_minor >= 0", name="ck_payments_amount_nonnegative"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_payment_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="requires_action")
    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    order: Mapped[Order] = relationship(back_populates="payments")

    def __init__(
        self,
        *,
        id: str | None = None,
        order_id: str | None = None,
        order: Order | None = None,
        provider: str | None = None,
        provider_payment_reference: str | None = None,
        amount_minor: int = 0,
        currency: str | None = None,
        status: str = "requires_action",
        provider_metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("pay_")
        self.order_id = order_id or (order.id if order is not None else None)
        self.provider = (provider or "").strip()
        self.provider_payment_reference = (provider_payment_reference or "").strip()
        self.amount_minor = int(amount_minor)
        self.currency = _normalize_currency(currency)
        self.status = status
        self.provider_metadata = provider_metadata or {}
        self.idempotency_key = idempotency_key
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        if order is not None:
            self.order = order
        self.validate()

    def validate(self) -> None:
        if not self.provider:
            raise ValueError("Payment provider is required.")
        if not self.provider_payment_reference:
            raise ValueError("Provider payment reference is required.")
        if self.amount_minor < 0:
            raise ValueError("Payment amount cannot be negative.")
        if self.status not in {
            "requires_action",
            "authorized",
            "paid",
            "failed",
            "refunded",
            "partially_refunded",
        }:
            raise ValueError("Unknown payment status.")


class OrderStatusUpdate(Base):
    __tablename__ = "order_status_updates"
    __table_args__ = (
        CheckConstraint(
            "previous_status IN ('pending_payment','accepted','preparing','ready_for_pickup','out_for_delivery','fulfilled','cancelled')",
            name="ck_order_status_updates_previous_status",
        ),
        CheckConstraint(
            "new_status IN ('pending_payment','accepted','preparing','ready_for_pickup','out_for_delivery','fulfilled','cancelled')",
            name="ck_order_status_updates_new_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    estimate_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    customer_visible: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    order: Mapped[Order] = relationship(back_populates="status_updates")

    def __init__(
        self,
        *,
        id: str | None = None,
        order_id: str | None = None,
        order: Order | None = None,
        previous_status: str | None = None,
        new_status: str | None = None,
        actor: str | None = None,
        source: str = "system",
        estimate_minutes: int | None = None,
        customer_visible: bool = True,
        created_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("osu_")
        self.order_id = order_id or (order.id if order is not None else None)
        self.previous_status = (previous_status or "").strip()
        self.new_status = (new_status or "").strip()
        self.actor = (actor or "").strip()
        self.source = source
        self.estimate_minutes = estimate_minutes
        self.customer_visible = customer_visible
        self.created_at = created_at or utcnow()
        if order is not None:
            self.order = order
        self.validate()

    def validate(self) -> None:
        if not self.previous_status or not self.new_status:
            raise ValueError("Order status changes require previous and new statuses.")
        if not self.actor:
            raise ValueError("Order status updates require an actor identifier.")
        allowed = {
            "pending_payment",
            "accepted",
            "preparing",
            "ready_for_pickup",
            "out_for_delivery",
            "fulfilled",
            "cancelled",
        }
        if self.previous_status not in allowed or self.new_status not in allowed:
            raise ValueError("Unknown order status value.")


class MealPrepStep(Base):
    """One kitchen preparation step for a single meal on an order.

    Every meal purchase is tracked through the same four steps —
    Gathering ingredients, Preparing meal, Finishing up, Packaging meal —
    with per-meal estimated durations.
    """

    __tablename__ = "meal_prep_steps"
    __table_args__ = (
        CheckConstraint("sequence >= 0", name="ck_meal_prep_steps_sequence_nonnegative"),
        CheckConstraint(
            "estimated_minutes > 0", name="ck_meal_prep_steps_estimated_minutes_positive"
        ),
        CheckConstraint(
            "step_name IN ('Gathering ingredients','Preparing meal','Finishing up','Packaging meal')",
            name="ck_meal_prep_steps_step_name",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_item_id: Mapped[str] = mapped_column(
        ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False
    )
    step_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    estimated_completion_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    order_item: Mapped[OrderItem] = relationship(back_populates="prep_steps")

    def __init__(
        self,
        *,
        id: str | None = None,
        order_item_id: str | None = None,
        order_item: OrderItem | None = None,
        step_name: str | None = None,
        sequence: int = 0,
        estimated_minutes: int = 1,
        started_at: datetime | None = None,
        estimated_completion_at: datetime | None = None,
        created_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("mps_")
        self.order_item_id = order_item_id or (
            order_item.id if order_item is not None else None
        )
        self.step_name = (step_name or "").strip()
        self.sequence = int(sequence)
        self.estimated_minutes = int(estimated_minutes)
        self.started_at = started_at or utcnow()
        self.estimated_completion_at = estimated_completion_at or self.started_at
        self.created_at = created_at or utcnow()
        if order_item is not None:
            self.order_item = order_item
        self.validate()

    def validate(self) -> None:
        if self.step_name not in MEAL_PREP_STEPS:
            raise ValueError("Unknown meal preparation step.")
        if self.sequence < 0:
            raise ValueError("Meal preparation steps require a non-negative sequence.")
        if self.estimated_minutes <= 0:
            raise ValueError("Meal preparation steps require a positive estimated duration.")
        if self.estimated_completion_at < self.started_at:
            raise ValueError("A step cannot be estimated to complete before it starts.")


def validate_order(order: Order) -> Order:
    order.validate()
    return order


def validate_order_item(item: OrderItem) -> OrderItem:
    item.validate()
    return item


def validate_payment(payment: Payment) -> Payment:
    payment.validate()
    return payment


def validate_status_update(update: OrderStatusUpdate) -> OrderStatusUpdate:
    update.validate()
    return update


__all__ = [
    "FulfillmentMethod",
    "MEAL_PREP_STEPS",
    "MealPrepStep",
    "Order",
    "OrderItem",
    "OrderStatus",
    "OrderStatusUpdate",
    "Payment",
    "PaymentStatus",
    "validate_order",
    "validate_order_item",
    "validate_payment",
    "validate_status_update",
]
