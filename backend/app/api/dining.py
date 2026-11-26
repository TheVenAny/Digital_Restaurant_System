from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import generate_opaque_id, utc_isoformat, utcnow
from app.domain.dining import (
    DiningTable,
    DiningTableSession,
    ServiceRequest,
    TableAssignment,
    require_active_table_session,
)
from app.domain.locations import get_active_location
from app.domain.menu import MenuItem, MenuItemLocation
from app.domain.orders.models import Order, OrderItem
from app.domain.staff import StaffAccount, get_location_grant
from app.services.billing import BillingError, checkout_table_bill, get_table_bill
from app.services.dining_events import (
    publish_open_service_request_event,
    publish_service_request_update_event,
)
from app.services.meal_tracking import serialize_meal_prep
from app.services.orders import CheckoutValidationError, build_checkout_order_items, validate_checkout

router = APIRouter(tags=["Dining"])


class TableOrderLineInput(BaseModel):
    menuItemId: str
    quantity: int = Field(default=1, ge=1, le=50)
    optionIds: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=500)
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class TableOrderRequest(BaseModel):
    items: list[TableOrderLineInput]
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class ServiceRequestInput(BaseModel):
    requestType: str = Field(..., pattern=r"^(server|bill|other)$")
    note: str | None = Field(default=None, max_length=500)
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class StaffServiceRequestInput(BaseModel):
    status: Literal["claimed", "handled"]


class TableBillCheckoutInput(BaseModel):
    tip: dict[str, Any] | None = None
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    @model_validator(mode="after")
    def validate_tip(self) -> "TableBillCheckoutInput":
        if self.tip is None:
            return self
        if not isinstance(self.tip, dict):
            raise ValueError("Tip must be a money object with amountMinor and currency.")
        amount_minor = self.tip.get("amountMinor")
        currency = self.tip.get("currency")
        if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or amount_minor < 0:
            raise ValueError("Tip amountMinor must be a non-negative integer.")
        if not isinstance(currency, str) or len(currency) != 3:
            raise ValueError("Tip currency must be a valid ISO 4217 code.")
        return self


def _normalize_idempotency_key(value: str | None) -> str:
    if value is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An Idempotency-Key header is required.",
        )
    key = value.strip()
    if not 16 <= len(key) <= 128:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The Idempotency-Key header must be between 16 and 128 characters.",
        )
    return key


def _serialize_order_item(item: OrderItem, *, order_status: str) -> dict[str, Any]:
    option_ids: list[str] = []
    for choice in item.selected_options:
        if not isinstance(choice, dict):
            continue
        option_id = (
            choice.get("option_id")
            or choice.get("optionId")
            or choice.get("id")
            or choice.get("value")
            or ""
        )
        if option_id:
            option_ids.append(str(option_id))
    meal_tracking = serialize_meal_prep(item, order_status=order_status)
    return {
        "menuItemId": item.menu_item_id,
        "quantity": item.quantity,
        "name": item.item_name,
        "notes": item.notes,
        "optionIds": option_ids,
        "optionLabels": [
            choice["name"] for choice in item.selected_options
            if isinstance(choice, dict) and choice.get("name")
        ],
        "prepStatus": meal_tracking["prepStatus"],
        "prepSteps": meal_tracking["prepSteps"],
    }


def _serialize_order(order: Order) -> dict[str, Any]:
    payment_status = "requires_action"
    if order.payments:
        payment_status = order.payments[-1].status
    return {
        "id": order.id,
        "locationId": order.location_id,
        "fulfillmentMethod": order.fulfillment_method,
        "status": order.status,
        "paymentStatus": payment_status,
        "items": [
            _serialize_order_item(item, order_status=order.status)
            for item in order.items
        ],
        "total": {"amountMinor": order.total_minor, "currency": order.currency},
        "estimatedFulfillmentAt": None,
        "paymentAction": None,
        "updatedAt": utc_isoformat(order.updated_at),
    }


def _serialize_service_request(request: ServiceRequest) -> dict[str, Any]:
    return {
        "id": request.id,
        "tableId": request.table_id,
        "requestType": request.request_type,
        "note": request.note,
        "status": request.status,
        "staffMemberId": request.staff_member_id,
        "createdAt": utc_isoformat(request.created_at),
        "updatedAt": utc_isoformat(request.updated_at),
    }


def _staff_request_payload(
    request: ServiceRequest, table: DiningTable, staff: StaffAccount
) -> dict[str, Any]:
    return {
        **_serialize_service_request(request),
        "tableLabel": table.table_label,
        "locationId": table.location_id,
        "claimedByName": staff.display_name if request.staff_member_id == staff.id else None,
    }


def _require_service_staff(db: Session, subject: str, location_id: str) -> StaffAccount:
    staff = db.get(StaffAccount, subject)
    if (
        staff is None
        or not staff.is_active
        or not location_id.strip()
        or get_location_grant(db, subject, location_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This staff member is not authorized for the requested location.",
        )
    return staff


def _active_service_assignments():
    now = utcnow()
    return (
        select(TableAssignment)
        .where(
            TableAssignment.table_id == DiningTable.id,
            TableAssignment.status == "assigned",
            TableAssignment.assigned_at <= now,
            or_(TableAssignment.released_at.is_(None), TableAssignment.released_at > now),
        )
        .order_by(TableAssignment.assigned_at.desc(), TableAssignment.id.desc())
        .limit(1)
        .correlate(DiningTable)
    )


def _assigned_service_requests(subject: str):
    assigned_staff = _active_service_assignments().with_only_columns(
        TableAssignment.staff_member_id
    ).scalar_subquery()
    session_start = (
        select(func.max(DiningTableSession.started_at))
        .where(
            DiningTableSession.table_id == DiningTable.id,
            DiningTableSession.status == "active",
            DiningTableSession.ended_at.is_(None),
        )
        .correlate(DiningTable)
        .scalar_subquery()
    )
    return (
        select(ServiceRequest, DiningTable)
        .join(DiningTable, ServiceRequest.table_id == DiningTable.id)
        .where(
            DiningTable.active.is_(True),
            assigned_staff == subject,
            ServiceRequest.created_at >= session_start,
        )
    )


@router.get("/staff/service-requests", summary="List requests for tables assigned to staff")
def list_staff_service_requests(
    locationId: str,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    staff = _require_service_staff(db, identity.subject, locationId)
    rows = db.execute(
        _assigned_service_requests(identity.subject)
        .where(
            DiningTable.location_id == locationId,
            ServiceRequest.status.in_(("open", "claimed", "handled")),
        )
        .order_by(ServiceRequest.created_at, ServiceRequest.id)
    )
    return [_staff_request_payload(request, table, staff) for request, table in rows]


@router.patch("/staff/service-requests/{requestId}", summary="Claim or handle a table request")
def update_staff_service_request(
    requestId: str,
    payload: StaffServiceRequestInput,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    row = db.execute(
        _assigned_service_requests(identity.subject)
        .where(ServiceRequest.id == requestId)
        .with_for_update(of=ServiceRequest)
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This service request is not assigned to you at an active table.",
        )
    request, table = row
    staff = _require_service_staff(db, identity.subject, table.location_id)

    if request.status == payload.status and request.staff_member_id == staff.id:
        return _staff_request_payload(request, table, staff)
    if payload.status == "claimed" and request.status == "open":
        request.claim(staff_member_id=staff.id)
    elif payload.status == "handled" and request.status == "claimed":
        request.staff_member_id = staff.id
        request.handle()
    else:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The service request cannot be moved to the requested status.",
        )

    publish_service_request_update_event(db, table, request, recipient_staff_id=staff.id)
    response = _staff_request_payload(request, table, staff)
    db.commit()
    return response


@router.get(
    "/tables/{tableId}/bill",
    summary="Review the current bill for an active table",
)
def get_table_bill_endpoint(
    tableId: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    table = db.get(DiningTable, tableId)
    if table is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Table not found.",
        )

    current_session = table.current_session
    try:
        require_active_table_session(table, current_session)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or not currently serving.",
        ) from exc

    return get_table_bill(db, tableId)


@router.post(
    "/tables/{tableId}/bill/checkout",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Settle a table bill with an optional tip",
)
def checkout_table_bill_endpoint(
    tableId: str,
    payload: TableBillCheckoutInput = Body(default_factory=dict),
    db: Annotated[Session, Depends(get_db)] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    table = db.get(DiningTable, tableId)
    if table is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Table not found.",
        )

    current_session = table.current_session
    try:
        require_active_table_session(table, current_session)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or not currently serving.",
        ) from exc

    key = _normalize_idempotency_key(idempotency_key)
    tip_money = payload.tip or {"amountMinor": 0, "currency": "USD"}
    tip_minor = int(tip_money.get("amountMinor", 0))
    try:
        response = checkout_table_bill(
            db,
            tableId,
            tip_minor=tip_minor,
            idempotency_key=key,
        )
    except BillingError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return response


@router.post(
    "/tables/{tableId}/service-requests",
    status_code=status.HTTP_201_CREATED,
    summary="Request assistance at an active table",
)
def create_service_request(
    tableId: str,
    payload: ServiceRequestInput,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    table = db.get(DiningTable, tableId)
    if table is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or has no service assignment.",
        )

    current_session = table.current_session
    active_assignment = db.scalar(
        _active_service_assignments()
        .join(DiningTable, TableAssignment.table_id == DiningTable.id)
        .where(DiningTable.id == table.id)
    )
    try:
        require_active_table_session(
            table,
            current_session,
            check_assignment=True,
            assignment=active_assignment,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or has no service assignment.",
        ) from exc

    request = ServiceRequest(
        table_id=table.id,
        request_type=payload.requestType,
        note=payload.note,
        status="open",
    )
    db.add(request)
    publish_open_service_request_event(db, table, active_assignment, request)
    db.commit()
    db.refresh(request)
    return _serialize_service_request(request)


@router.post(
    "/tables/{tableId}/orders",
    status_code=status.HTTP_201_CREATED,
    summary="Submit an order for an active dine-in table",
)
def create_dining_order(
    tableId: str,
    payload: TableOrderRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    table = db.get(DiningTable, tableId)
    if table is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or not currently serving.",
        )

    current_session = table.current_session
    try:
        require_active_table_session(table, current_session)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table is inactive or not currently serving.",
        ) from exc

    if not payload.items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one order item is required.",
        )

    location = get_active_location(db, table.location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Table location is not currently available.",
        )

    order_payload: list[dict[str, Any]] = []
    for item in payload.items:
        menu_item = db.get(MenuItem, item.menuItemId)
        if menu_item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Menu item '{item.menuItemId}' was not found.",
            )
        location_item = db.scalar(
            select(MenuItemLocation).where(
                MenuItemLocation.location_id == table.location_id,
                MenuItemLocation.menu_item_id == item.menuItemId,
            )
        )
        unit_price_minor = (
            location_item.price_minor if location_item is not None and location_item.price_minor is not None else menu_item.price_minor
        )
        order_payload.append(
            {
                "menuItemId": item.menuItemId,
                "quantity": item.quantity,
                "optionIds": item.optionIds,
                "notes": item.notes,
                "unit_price_minor": int(unit_price_minor),
                "currency": menu_item.currency,
            }
        )

    try:
        totals = validate_checkout(
            items=order_payload,
            location_id=table.location_id,
            fulfillment_method="dine_in",
            db=db,
        )
    except CheckoutValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    order_items = build_checkout_order_items(totals)

    order = Order(
        id=generate_opaque_id("ord_"),
        customer_id=None,
        guest_reference=None,
        source="dine_in",
        location_id=table.location_id,
        fulfillment_method="dine_in",
        table_id=table.id,
        status="pending_payment",
        subtotal_minor=totals.subtotal_minor,
        discount_minor=totals.discount_minor,
        tax_minor=totals.tax_minor,
        fees_minor=totals.fees_minor,
        tip_minor=totals.tip_minor,
        total_minor=totals.total_minor,
        currency=totals.currency,
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


__all__ = ["router"]
