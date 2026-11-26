from __future__ import annotations

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.domain.common import utc_isoformat, utcnow
from app.domain.dining import DiningTable, ServiceRequest, TableAssignment
from app.events.outbox import DEFAULT_EVENT_STORE, EventEnvelope


def publish_table_assignment_event(session: Session, assignment: TableAssignment) -> EventEnvelope:
    table = assignment.table or next(
        (
            candidate
            for candidate in session.new
            if isinstance(candidate, DiningTable) and candidate.id == assignment.table_id
        ),
        None,
    )
    if table is None:
        table = session.get(DiningTable, assignment.table_id)
    if table is None:
        raise ValueError("A table assignment event requires an existing dining table.")

    return DEFAULT_EVENT_STORE.append(
        session,
        "table.assignment_changed",
        "table",
        table.id,
        location_id=table.location_id,
        data={
            "assignmentId": assignment.id,
            "tableId": table.id,
            "tableLabel": table.table_label,
            "recipientStaffId": assignment.staff_member_id,
            "status": assignment.status,
        },
        occurred_at=utcnow(),
    )


def publish_open_service_request_event(
    session: Session,
    table: DiningTable,
    assignment: TableAssignment,
    request: ServiceRequest,
) -> EventEnvelope:
    if request.status != "open":
        raise ValueError("Only open service requests can be published as new requests.")
    if request.table_id != table.id or assignment.table_id != table.id:
        raise ValueError("A service-request event must reference the assigned table.")
    if not assignment.is_active():
        raise ValueError("A service-request event requires an active table assignment.")

    return DEFAULT_EVENT_STORE.append(
        session,
        "service_request.created",
        "service_request",
        request.id,
        location_id=table.location_id,
        data={
            "requestId": request.id,
            "tableId": table.id,
            "tableLabel": table.table_label,
            "requestType": request.request_type,
            "status": request.status,
            "createdAt": utc_isoformat(request.created_at),
            "recipientStaffId": assignment.staff_member_id,
        },
        occurred_at=request.created_at,
    )


def publish_service_request_update_event(
    session: Session,
    table: DiningTable,
    request: ServiceRequest,
    *,
    recipient_staff_id: str,
) -> EventEnvelope:
    return DEFAULT_EVENT_STORE.append(
        session,
        "service_request.updated",
        "service_request",
        request.id,
        location_id=table.location_id,
        data={
            "requestId": request.id,
            "tableId": table.id,
            "tableLabel": table.table_label,
            "requestType": request.request_type,
            "status": request.status,
            "staffMemberId": request.staff_member_id,
            "updatedAt": utc_isoformat(request.updated_at),
            "recipientStaffId": recipient_staff_id,
        },
        occurred_at=request.updated_at,
    )


@event.listens_for(Session, "before_flush")
def _publish_table_assignment_changes(
    session: Session, flush_context: object, instances: object
) -> None:
    for assignment in session.new.union(session.dirty):
        if not isinstance(assignment, TableAssignment):
            continue

        state = inspect(assignment)
        if state.pending or any(
            state.attrs[field].history.has_changes()
            for field in ("table_id", "staff_member_id", "status", "assigned_at", "released_at")
        ):
            publish_table_assignment_event(session, assignment)


__all__ = [
    "publish_open_service_request_event",
    "publish_service_request_update_event",
    "publish_table_assignment_event",
]
