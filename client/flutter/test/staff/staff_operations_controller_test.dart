import 'dart:async';

import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:digital_restaurant_system/staff/staff.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('keeps the order queue available when table service fails', () async {
    final gateway = _StaffGateway()
      ..serviceRequestError = StateError('Not found');
    final live = _LiveClient();
    final controller = StaffOperationsController(
      gateway: gateway,
      liveClient: live,
      locationId: 'restaurant-1',
    );
    await controller.initialize();

    expect(controller.orders.single.status, StaffOrderStatus.accepted);
    expect(controller.errorMessage, isNull);
    expect(controller.serviceRequestsErrorMessage, contains('Not found'));

    await controller.updateOrderStatus(
      'order-1',
      const StaffStatusUpdateDraft(status: StaffOrderStatus.preparing),
    );
    expect(controller.orders.single.status, StaffOrderStatus.preparing);
    expect(controller.errorMessage, isNull);
    controller.dispose();
    await live.dispose();
  });

  test(
    'propagates status updates and clears data when access is revoked',
    () async {
      final gateway = _StaffGateway();
      final live = _LiveClient();
      final controller = StaffOperationsController(
        gateway: gateway,
        liveClient: live,
        locationId: 'restaurant-1',
        idempotencyKeyProvider: () => '0123456789abcdef',
      );

      await controller.initialize();
      expect(controller.orders.single.status, StaffOrderStatus.accepted);

      await controller.updateOrderStatus(
        'order-1',
        const StaffStatusUpdateDraft(status: StaffOrderStatus.preparing),
      );
      expect(controller.orders.single.status, StaffOrderStatus.preparing);

      live.addError(
        const SubscriptionRejectedException(
          code: 'grant_revoked',
          message: 'Revoked',
          resource: ApiResource(
            kind: ApiResourceKind.staffQueue,
            id: 'restaurant-1',
          ),
        ),
      );
      await Future<void>.delayed(Duration.zero);

      expect(controller.accessDenied, isTrue);
      expect(controller.orders, isEmpty);
      expect(controller.serviceRequests, isEmpty);
      controller.dispose();
      await live.dispose();
    },
  );
}

final class _StaffGateway implements StaffOperationsGateway {
  StaffQueueOrder order = _order(StaffOrderStatus.accepted);
  Object? serviceRequestError;

  @override
  Future<List<StaffQueueOrder>> getStaffQueue(String locationId) async => [
    order,
  ];

  @override
  Future<List<StaffServiceRequest>> getServiceRequests(
    String locationId,
  ) async {
    if (serviceRequestError case final error?) throw error;
    return const [];
  }

  @override
  Future<StaffQueueOrder> updateOrderStatus(
    String orderId,
    StaffStatusUpdateDraft draft,
  ) async {
    order = _order(draft.status);
    return order;
  }

  @override
  Future<void> createStaffOrder(
    StaffEnteredOrderDraft draft, {
    required String idempotencyKey,
  }) async {}

  @override
  Future<void> updateServiceRequest(StaffServiceRequestUpdate update) async {}
}

StaffQueueOrder _order(StaffOrderStatus status) => StaffQueueOrder(
  id: 'order-1',
  locationId: 'restaurant-1',
  fulfillmentMethod: StaffFulfillmentMethod.pickup,
  status: status,
  lines: const [],
  total: const MenuMoney(amountMinor: 1299, currency: 'USD'),
  updatedAt: DateTime.utc(2026, 11, 9),
);

final class _LiveClient implements LiveEventClient {
  final _events = StreamController<ApiEvent>.broadcast(sync: true);
  final _errors = StreamController<Object>.broadcast(sync: true);

  @override
  Stream<ApiEvent> get events => _events.stream;
  @override
  Stream<Object> get errors => _errors.stream;
  @override
  Future<void> connect() async {}
  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {}
  @override
  void unsubscribe(ApiResource resource) {}

  void addError(Object error) => _errors.add(error);

  Future<void> dispose() async {
    await _events.close();
    await _errors.close();
  }
}
