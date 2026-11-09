import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/staff/orders/orders.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows a location-scoped order and queue actions', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final order = _order();
    StaffQueueOrder? opened;
    var refreshes = 0;
    var records = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: StaffOrderQueueScreen(
          locationName: 'Main Restaurant',
          orders: [order],
          onOpenOrder: (value) => opened = value,
          onRefresh: () => refreshes++,
          onRecordOrder: () => records++,
        ),
      ),
    );

    expect(find.text('Main Restaurant order queue'), findsOneWidget);
    expect(find.text('Order order-12'), findsOneWidget);
    expect(find.text('2× Garden Pizza'), findsOneWidget);
    expect(find.text('Pickup'), findsOneWidget);

    await tester.tap(find.text('Order order-12'));
    await tester.tap(find.byTooltip('Refresh order queue'));
    await tester.tap(find.text('Record order'));

    expect(opened, same(order));
    expect(refreshes, 1);
    expect(records, 1);
  });

  testWidgets('surfaces a location access error with a retry', (tester) async {
    var retries = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: StaffOrderQueueScreen(
          locationName: 'Truck One',
          orders: const [],
          errorMessage: 'You no longer have access to this location.',
          onOpenOrder: (_) {},
          onRefresh: () => retries++,
          onRecordOrder: () {},
        ),
      ),
    );

    expect(
      find.text('You no longer have access to this location.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Retry'));
    expect(retries, 1);
  });
}

StaffQueueOrder _order() => StaffQueueOrder(
  id: 'order-123456789',
  locationId: 'restaurant-1',
  fulfillmentMethod: StaffFulfillmentMethod.pickup,
  status: StaffOrderStatus.accepted,
  lines: const [
    StaffOrderLine(menuItemId: 'item-1', name: 'Garden Pizza', quantity: 2),
  ],
  total: const MenuMoney(amountMinor: 2598, currency: 'USD'),
  estimatedFulfillmentAt: DateTime.utc(2026, 11, 4, 19, 30),
  updatedAt: DateTime.utc(2026, 11, 4, 19),
);
