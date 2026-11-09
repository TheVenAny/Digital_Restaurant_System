import 'package:digital_restaurant_system/staff/service/service.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows assignments and lets staff claim or handle requests', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1200, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final updates = <StaffServiceRequestUpdate>[];

    await tester.pumpWidget(
      MaterialApp(
        home: TableServiceDashboard(
          locationName: 'Main Restaurant',
          assignments: [
            StaffTableAssignment(
              tableId: 'table-1',
              tableLabel: 'Table 1',
              locationId: 'restaurant-1',
              assignedStaffNames: const ['Alex'],
              activeSince: DateTime.utc(2026, 11, 4, 18),
            ),
          ],
          requests: [
            StaffServiceRequest(
              id: 'request-1',
              tableId: 'table-1',
              tableLabel: 'Table 1',
              type: StaffServiceRequestType.server,
              status: StaffServiceRequestStatus.open,
              note: 'Need napkins',
              createdAt: DateTime.utc(2026, 11, 4, 18, 5),
            ),
            StaffServiceRequest(
              id: 'request-2',
              tableId: 'table-2',
              tableLabel: 'Table 2',
              type: StaffServiceRequestType.bill,
              status: StaffServiceRequestStatus.claimed,
              claimedByName: 'Sam',
              createdAt: DateTime.utc(2026, 11, 4, 18, 10),
            ),
            StaffServiceRequest(
              id: 'request-3',
              tableId: 'table-3',
              tableLabel: 'Table 3',
              type: StaffServiceRequestType.other,
              status: StaffServiceRequestStatus.handled,
              createdAt: DateTime.utc(2026, 11, 4, 18, 15),
            ),
          ],
          onUpdateRequest: updates.add,
          onRefresh: () {},
        ),
      ),
    );

    expect(find.text('Table 1'), findsWidgets);
    expect(find.text('Need napkins'), findsOneWidget);
    expect(find.textContaining('Table 3'), findsNothing);

    await tester.tap(find.text('Claim request'));
    await tester.tap(find.text('Mark handled'));

    expect(updates, hasLength(2));
    expect(updates.first.action, StaffServiceRequestAction.claim);
    expect(updates.last.action, StaffServiceRequestAction.handle);
  });
}
