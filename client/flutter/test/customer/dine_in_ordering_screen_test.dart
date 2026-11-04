import 'package:digital_restaurant_system/customer/dining/dining.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const session = DiningTableSession(
    tableId: 'table-1',
    tableLabel: 'Table 1',
    locationName: 'Main Restaurant',
    state: DiningTableState.active,
  );
  const item = CustomerMenuItem(
    id: 'pizza-1',
    name: 'Garden Pizza',
    price: MenuMoney(amountMinor: 1299, currency: 'USD'),
    available: true,
  );

  testWidgets('offers menu, cart, assistance, and bill actions', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var adds = 0;
    var cartViews = 0;
    var requests = 0;
    var billViews = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: DineInMenuScreen(
          session: session,
          items: const [item],
          cartItemCount: 1,
          onAddItem: (_) => adds++,
          onViewOrder: () => cartViews++,
          onRequestAssistance: () => requests++,
          onViewBill: () => billViews++,
        ),
      ),
    );

    expect(find.text('Garden Pizza'), findsOneWidget);
    await tester.tap(find.text('Add item'));
    await tester.tap(find.byTooltip('Review table order'));
    await tester.tap(find.byTooltip('Request assistance'));
    await tester.tap(find.byTooltip('View bill'));
    expect(adds, 1);
    expect(cartViews, 1);
    expect(requests, 1);
    expect(billViews, 1);
  });

  testWidgets('reviews and submits a table-linked order', (tester) async {
    var submits = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: TableOrderReviewScreen(
          session: session,
          lines: const [
            DiningCartLine(
              menuItemId: 'pizza-1',
              name: 'Garden Pizza',
              quantity: 1,
              lineTotal: MenuMoney(amountMinor: 1299, currency: 'USD'),
            ),
          ],
          total: const MenuMoney(amountMinor: 1299, currency: 'USD'),
          onSubmitOrder: () => submits++,
        ),
      ),
    );

    expect(find.textContaining('Table 1'), findsOneWidget);
    await tester.tap(find.text('Send order to kitchen'));
    expect(submits, 1);
  });
}
