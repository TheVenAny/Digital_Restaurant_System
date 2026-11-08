from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.domain.dining import DiningTable, TableAssignment
from app.events.models import EventRecord, OutboxRecord


def test_table_assignment_changes_are_outboxed_transactionally(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'dining-events.sqlite'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)

    try:
        with factory() as session:
            session.add_all(
                [
                    DiningTable(
                        id="table-1",
                        location_id="location-1",
                        table_label="A1",
                    ),
                    TableAssignment(
                        id="assignment-1",
                        table_id="table-1",
                        staff_member_id="staff-1",
                    ),
                ]
            )
            session.flush()
            assert session.scalar(select(EventRecord)) is not None
            session.rollback()

        with factory() as session:
            assert session.scalar(select(EventRecord)) is None
            assert session.scalar(select(OutboxRecord)) is None

            session.add_all(
                [
                    DiningTable(
                        id="table-1",
                        location_id="location-1",
                        table_label="A1",
                    ),
                    TableAssignment(
                        id="assignment-1",
                        table_id="table-1",
                        staff_member_id="staff-1",
                    ),
                ]
            )
            session.commit()

        with factory() as session:
            assignment = session.get(TableAssignment, "assignment-1")
            assert assignment is not None
            assignment.release()
            session.commit()

        with factory() as session:
            events = session.scalars(select(EventRecord).order_by(EventRecord.sequence)).all()
            assert [record.event_type for record in events] == [
                "table.assignment_changed",
                "table.assignment_changed",
            ]
            assert events[0].payload["resource"] == {
                "kind": "table",
                "id": "table-1",
                "locationId": "location-1",
            }
            assert events[0].payload["data"]["recipientStaffId"] == "staff-1"
            assert events[0].payload["data"]["status"] == "assigned"
            assert events[1].payload["data"]["status"] == "released"
            outbox_records = session.scalars(select(OutboxRecord)).all()
            assert len(outbox_records) == 2
            assert all(record.status == "pending" for record in outbox_records)
    finally:
        engine.dispose()
