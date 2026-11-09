import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/staff/orders/orders.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('records an in-person dine-in order for the location', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(900, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    StaffEnteredOrderDraft? submitted;
    var adds = 0;
    int? removed;

    await tester.pumpWidget(
      MaterialApp(
        home: StaffOrderEntryScreen(
          locationId: 'restaurant-1',
          locationName: 'Main Restaurant',
          lines: const [
            StaffOrderLine(
              menuItemId: 'item-1',
              name: 'Garden Pizza',
              quantity: 1,
              lineTotal: MenuMoney(amountMinor: 1299, currency: 'USD'),
            ),
          ],
          onAddItem: () => adds++,
          onRemoveItem: (index) => removed = index,
          onSubmitOrder: (draft) => submitted = draft,
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('staff-order-source')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('In person').last);
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('staff-order-fulfillment')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Dine in').last);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Add menu item'));
    await tester.tap(find.byTooltip('Remove Garden Pizza'));
    await tester.tap(find.text('Add order to queue'));

    expect(adds, 1);
    expect(removed, 0);
    expect(submitted?.source, StaffOrderSource.inPerson);
    expect(submitted?.fulfillmentMethod, StaffFulfillmentMethod.dineIn);
    expect(submitted?.locationId, 'restaurant-1');
    expect(submitted?.lines, hasLength(1));
  });

  testWidgets('requires an item before submission', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: StaffOrderEntryScreen(
          locationId: 'truck-1',
          locationName: 'Truck One',
          lines: const [],
          onAddItem: () {},
          onRemoveItem: (_) {},
          onSubmitOrder: (_) {},
        ),
      ),
    );

    expect(
      find.text('Add at least one item to record the order.'),
      findsOneWidget,
    );
    expect(
      tester
          .widget<FilledButton>(
            find.widgetWithText(FilledButton, 'Add order to queue'),
          )
          .onPressed,
      isNull,
    );
  });
}
