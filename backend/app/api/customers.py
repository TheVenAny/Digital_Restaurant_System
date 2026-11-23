from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.customers import (
    CustomerPreference,
    get_customer,
    get_customer_preferences,
    save_customer_preferences,
)
from app.domain.locations import Location
from app.domain.orders.models import Order
from app.domain.rewards import (
    Reward,
    can_customer_use_reward,
    get_reward_account_by_customer,
)
from app.services.rewards import get_or_create_account_balance

router = APIRouter(prefix="/customers", tags=["Customers"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class PreferencesRequest(ApiModel):
    dietary_preferences: list[str] = Field(default_factory=list, alias="dietaryPreferences")


class PreferencesResponse(ApiModel):
    dietary_preferences: list[str] = Field(alias="dietaryPreferences")
    updated_at: datetime | None = Field(default=None, alias="updatedAt")


class MoneyResponse(ApiModel):
    amount_minor: int = Field(alias="amountMinor", ge=0)
    currency: str


class OrderItemResponse(ApiModel):
    name: str


class OrderHistoryItem(ApiModel):
    id: str
    location_name: str = Field(alias="locationName")
    placed_at: datetime = Field(alias="placedAt")
    status: str
    total: MoneyResponse
    items: list[OrderItemResponse]


class RewardOfferResponse(ApiModel):
    id: str
    name: str
    description: str
    points_cost: int = Field(alias="pointsCost", ge=0)
    eligible: bool
    ineligibility_reason: str | None = Field(default=None, alias="ineligibilityReason")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")


class RewardAccountResponse(ApiModel):
    points_balance: int = Field(alias="pointsBalance", ge=0)
    enrolled: bool
    offers: list[RewardOfferResponse]


def _require_customer(db: Session, identity: AuthIdentity):
    customer = get_customer(db, identity.subject)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer account not found",
        )
    return customer


def _preferences_response(db: Session, customer_id: str) -> PreferencesResponse:
    rows = (
        db.query(CustomerPreference)
        .filter(CustomerPreference.customer_id == customer_id)
        .order_by(CustomerPreference.preference_key)
        .all()
    )
    values = [
        value
        for value in get_customer_preferences(db, customer_id).values()
        if value
    ]
    updated_at = max((row.updated_at for row in rows), default=None)
    return PreferencesResponse(
        dietary_preferences=values,
        updated_at=updated_at,
    )


@router.get(
    "/me/preferences",
    response_model=PreferencesResponse,
    summary="Load dietary preferences for an account customer",
)
async def get_preferences(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> PreferencesResponse:
    customer = _require_customer(db, identity)
    return _preferences_response(db, customer.id)


@router.put(
    "/me/preferences",
    response_model=PreferencesResponse,
    summary="Save dietary preferences for an account customer",
)
async def save_preferences(
    request: PreferencesRequest,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> PreferencesResponse:
    customer = _require_customer(db, identity)
    normalized = list(
        dict.fromkeys(value.strip() for value in request.dietary_preferences)
    )
    db.query(CustomerPreference).filter(
        CustomerPreference.customer_id == customer.id
    ).delete(synchronize_session=False)
    save_customer_preferences(
        db,
        customer.id,
        {
            f"dietary_{index}": value
            for index, value in enumerate(normalized)
            if value
        },
    )
    db.commit()
    return _preferences_response(db, customer.id)


@router.get(
    "/me/orders",
    response_model=list[OrderHistoryItem],
    summary="Review the signed-in customer's order history",
)
async def get_order_history(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> list[OrderHistoryItem]:
    customer = _require_customer(db, identity)
    orders = (
        db.query(Order)
        .filter(Order.customer_id == customer.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    location_names = {
        location.id: location.name
        for location in db.query(Location).filter(
            Location.id.in_({order.location_id for order in orders})
        )
    }
    return [
        OrderHistoryItem(
            id=order.id,
            location_name=location_names.get(order.location_id, order.location_id),
            placed_at=order.created_at,
            status=order.status,
            total=MoneyResponse(
                amount_minor=order.total_minor,
                currency=order.currency,
            ),
            items=[OrderItemResponse(name=item.item_name) for item in order.items],
        )
        for order in orders
    ]


@router.get(
    "/me/rewards",
    response_model=RewardAccountResponse,
    summary="Load reward balance and currently available offers",
)
async def get_rewards(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> RewardAccountResponse:
    customer = _require_customer(db, identity)
    account = get_reward_account_by_customer(db, customer.id)
    rewards = (
        db.query(Reward)
        .filter(Reward.active.is_(True))
        .order_by(Reward.name)
        .all()
    )
    offers: list[RewardOfferResponse] = []
    for reward in rewards:
        eligible, reason = can_customer_use_reward(db, customer.id, reward.id)
        offers.append(
            RewardOfferResponse(
                id=reward.id,
                name=reward.name,
                description=reward.description or "",
                points_cost=0,
                eligible=eligible,
                ineligibility_reason=reason,
                expires_at=reward.valid_until,
            )
        )
    return RewardAccountResponse(
        points_balance=get_or_create_account_balance(db, customer.id),
        enrolled=account is not None,
        offers=offers,
    )


__all__ = ["router"]
