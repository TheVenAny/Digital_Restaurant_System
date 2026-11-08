from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.orders.models import Order, Payment
from app.integrations.payments import HostedCheckoutGateway


class BillingError(ValueError):
    """Raised when a requested dine-in bill cannot be prepared or settled."""


@dataclass(frozen=True)
class TableBill:
    table_id: str
    subtotal_minor: int
    tax_minor: int
    discount_minor: int
    fees_minor: int
    amount_due_before_tip_minor: int
    tip_minor: int
    total_minor: int
    currency: str
    settled: bool
    lines: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tableId": self.table_id,
            "settled": self.settled,
            "subtotal": {"amountMinor": self.subtotal_minor, "currency": self.currency},
            "tax": {"amountMinor": self.tax_minor, "currency": self.currency},
            "discount": {"amountMinor": self.discount_minor, "currency": self.currency},
            "fees": {"amountMinor": self.fees_minor, "currency": self.currency},
            "amountDueBeforeTip": {
                "amountMinor": self.amount_due_before_tip_minor,
                "currency": self.currency,
            },
            "tip": {"amountMinor": self.tip_minor, "currency": self.currency},
            "total": {"amountMinor": self.total_minor, "currency": self.currency},
            "lines": self.lines,
        }


def _payment_status(order: Order) -> str:
    if not order.payments:
        return "requires_action"
    return order.payments[-1].status


def _open_table_orders(db: Session, table_id: str) -> list[Order]:
    orders = db.scalars(
        select(Order)
        .where(Order.table_id == table_id)
        .order_by(Order.created_at.asc())
    ).all()
    return [
        order
        for order in orders
        if order.status != "cancelled" and _payment_status(order) != "paid"
    ]


def get_table_bill(db: Session, table_id: str) -> dict[str, Any]:
    open_orders = _open_table_orders(db, table_id)
    if not open_orders:
        return {
            "tableId": table_id,
            "settled": True,
            "subtotal": {"amountMinor": 0, "currency": "USD"},
            "tax": {"amountMinor": 0, "currency": "USD"},
            "discount": {"amountMinor": 0, "currency": "USD"},
            "fees": {"amountMinor": 0, "currency": "USD"},
            "amountDueBeforeTip": {"amountMinor": 0, "currency": "USD"},
            "tip": {"amountMinor": 0, "currency": "USD"},
            "total": {"amountMinor": 0, "currency": "USD"},
            "lines": [],
        }

    currency = open_orders[0].currency
    subtotal_minor = sum(order.subtotal_minor for order in open_orders)
    tax_minor = sum(order.tax_minor for order in open_orders)
    discount_minor = sum(order.discount_minor for order in open_orders)
    fees_minor = sum(order.fees_minor for order in open_orders)
    amount_due_before_tip_minor = subtotal_minor - discount_minor + tax_minor + fees_minor
    tip_minor = 0
    total_minor = amount_due_before_tip_minor + tip_minor
    lines: list[dict[str, Any]] = []
    for order in open_orders:
        for item in order.items:
            lines.append(
                {
                    "name": item.item_name,
                    "quantity": item.quantity,
                    "lineTotal": {"amountMinor": item.line_total_minor, "currency": item.currency},
                }
            )

    return TableBill(
        table_id=table_id,
        subtotal_minor=subtotal_minor,
        tax_minor=tax_minor,
        discount_minor=discount_minor,
        fees_minor=fees_minor,
        amount_due_before_tip_minor=amount_due_before_tip_minor,
        tip_minor=tip_minor,
        total_minor=total_minor,
        currency=currency,
        settled=False,
        lines=lines,
    ).as_dict()


def checkout_table_bill(
    db: Session,
    table_id: str,
    *,
    tip_minor: int = 0,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if tip_minor < 0:
        raise BillingError("Optional tip cannot be negative.")

    open_orders = _open_table_orders(db, table_id)
    if not open_orders:
        raise BillingError("This table bill is already settled or has no open charges.")

    bill = get_table_bill(db, table_id)
    if isinstance(bill.get("amountDueBeforeTip"), dict):
        current_total_minor = int(bill["amountDueBeforeTip"]["amountMinor"])
    else:
        current_total_minor = 0

    if idempotency_key:
        existing = db.scalar(
            select(Payment)
            .where(Payment.idempotency_key == idempotency_key)
            .order_by(Payment.created_at.desc())
        )
        if existing is not None:
            provider_metadata = existing.provider_metadata or {}
            checkout_url = provider_metadata.get("checkout_url")
            if checkout_url:
                return {
                    "tableId": table_id,
                    "status": "checkout_started",
                    "bill": bill,
                    "paymentAction": {"type": "checkout_redirect", "redirectUrl": checkout_url},
                }

    gateway = HostedCheckoutGateway()
    payment_order = open_orders[0]
    payment_total_minor = current_total_minor + int(tip_minor)
    checkout_session = gateway.create_checkout_session(
        order_id=payment_order.id,
        amount_minor=payment_total_minor,
        currency=payment_order.currency,
        metadata={"table_id": table_id, "payment_type": "dine_in_bill", "tip_minor": tip_minor},
    )

    payment = Payment(
        order_id=payment_order.id,
        order=payment_order,
        provider=gateway.provider_name,
        provider_payment_reference=checkout_session.provider_reference,
        amount_minor=payment_total_minor,
        currency=payment_order.currency,
        status="requires_action",
        idempotency_key=idempotency_key or f"table-bill-{uuid4().hex}",
        provider_metadata={
            **(checkout_session.provider_metadata or {}),
            "table_id": table_id,
            "payment_type": "dine_in_bill",
            "checkout_url": checkout_session.checkout_url,
            "tip_minor": tip_minor,
        },
    )
    db.add(payment)
    db.flush()

    return {
        "tableId": table_id,
        "status": "checkout_started",
        "bill": {
            **bill,
            "tip": {"amountMinor": tip_minor, "currency": payment_order.currency},
            "total": {
                "amountMinor": current_total_minor + tip_minor,
                "currency": payment_order.currency,
            },
        },
        "paymentAction": {"type": "checkout_redirect", "redirectUrl": checkout_session.checkout_url},
    }


__all__ = [
    "BillingError",
    "TableBill",
    "checkout_table_bill",
    "get_table_bill",
]
