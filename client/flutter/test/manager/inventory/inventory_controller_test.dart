import 'dart:async';

import 'package:digital_restaurant_system/manager/inventory/inventory.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test(
    'keeps balances isolated and refreshes after menu availability events',
    () async {
      final live = _LiveClient();
      var reloads = 0;
      final controller = InventoryController(
        locationId: 'location-a',
        gateway: _InventoryGateway(),
        liveClient: live,
        reload: (_) async {
          reloads++;
          return [_balance('location-a'), _balance('location-b')];
        },
      );

      await controller.initialize();
      expect(controller.balances, hasLength(1));
      expect(controller.balances.single.locationId, 'location-a');

      live.add(
        ApiEvent(
          eventId: 'menu-1',
          eventType: 'menu.availability_changed',
          occurredAt: DateTime.utc(2026, 11, 21),
          resource: const ApiResource(
            kind: ApiResourceKind.locationOperations,
            id: 'location-a',
          ),
          data: const {},
        ),
      );
      await Future<void>.delayed(Duration.zero);
      await Future<void>.delayed(Duration.zero);

      expect(reloads, 2);
      expect(controller.balances.single.locationId, 'location-a');
      controller.dispose();
      await live.dispose();
    },
  );
}

InventoryBalanceSnapshot _balance(String locationId) =>
    InventoryBalanceSnapshot(
      ingredientId: 'tomato',
      ingredientName: 'Tomatoes',
      locationId: locationId,
      locationName: locationId,
      quantity: 4,
      unit: 'lb',
      lowStockThreshold: 5,
      updatedAt: DateTime.utc(2026, 11, 21),
    );

final class _InventoryGateway implements InventoryGateway {
  @override
  Future<InventoryBalanceSnapshot> adjustInventory({
    required String locationId,
    required String ingredientId,
    required InventoryAdjustmentDraft adjustment,
  }) async => _balance(locationId);

  @override
  Future<List<InventoryBalanceSnapshot>> loadInventory(
    String locationId,
  ) async => [_balance(locationId)];
}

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

  void add(ApiEvent event) => _events.add(event);

  Future<void> dispose() async {
    await _events.close();
    await _errors.close();
  }
}
