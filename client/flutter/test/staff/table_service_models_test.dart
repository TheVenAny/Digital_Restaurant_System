import 'package:digital_restaurant_system/staff/service/service.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('only open requests can be claimed and claimed requests handled', () {
    final open = StaffServiceRequest(
      id: 'request-1',
      tableId: 'table-1',
      tableLabel: 'Table 1',
      type: StaffServiceRequestType.server,
      status: StaffServiceRequestStatus.open,
      createdAt: DateTime.utc(2026, 11, 4),
    );
    final claimed = StaffServiceRequest(
      id: 'request-2',
      tableId: 'table-2',
      tableLabel: 'Table 2',
      type: StaffServiceRequestType.bill,
      status: StaffServiceRequestStatus.claimed,
      createdAt: DateTime.utc(2026, 11, 4),
    );

    expect(open.canClaim, isTrue);
    expect(open.canHandle, isFalse);
    expect(claimed.canClaim, isFalse);
    expect(claimed.canHandle, isTrue);
    expect(
      const StaffServiceRequestUpdate(
        requestId: 'request-1',
        action: StaffServiceRequestAction.claim,
      ).toJson(),
      {'status': 'claimed'},
    );
  });
}
