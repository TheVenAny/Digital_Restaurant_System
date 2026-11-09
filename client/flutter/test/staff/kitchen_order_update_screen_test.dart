import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/staff/orders/orders.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('advances status and records a revised estimate', (tester) async {
    final now = DateTime.utc(2026, 11, 4, 19);
    StaffStatusUpdateDraft? submitted;

    await tester.pumpWidget(
      MaterialApp(
        home: KitchenOrderUpdateScreen(
          order: StaffQueueOrder(
            id: 'order-1',
            locationId: 'restaurant-1',
            fulfillmentMethod: StaffFulfillmentMethod.pickup,
            status: StaffOrderStatus.accepted,
            lines: const [
              StaffOrderLine(
                menuItemId: 'item-1',
                name: 'Garden Pizza',
                quantity: 1,
              ),
            ],
            total: const MenuMoney(amountMinor: 1299, currency: 'USD'),
            updatedAt: now,
          ),
          now: () => now,
          onSubmitUpdate: (draft) => submitted = draft,
        ),
      ),
    );

    expect(find.text('Preparing'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('estimate-minutes')), '20');
    await tester.tap(find.text('Save status update'));

    expect(submitted?.status, StaffOrderStatus.preparing);
    expect(
      submitted?.estimatedFulfillmentAt,
      DateTime.utc(2026, 11, 4, 19, 20),
    );
  });

  testWidgets('does not offer updates for a completed order', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: KitchenOrderUpdateScreen(
          order: StaffQueueOrder(
            id: 'order-2',
            locationId: 'restaurant-1',
            fulfillmentMethod: StaffFulfillmentMethod.pickup,
            status: StaffOrderStatus.fulfilled,
            lines: const [],
            total: const MenuMoney(amountMinor: 0, currency: 'USD'),
            updatedAt: DateTime.utc(2026, 11, 4),
          ),
          onSubmitUpdate: (_) {},
        ),
      ),
    );

    expect(
      find.text('This order has no available status updates.'),
      findsOneWidget,
    );
    expect(find.text('Save status update'), findsNothing);
  });
}
