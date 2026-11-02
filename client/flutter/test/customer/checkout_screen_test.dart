import 'package:digital_restaurant_system/customer/checkout/checkout.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const checkout = CheckoutViewData(
    locationId: 'restaurant-1',
    locationName: 'Main Restaurant',
    fulfillmentMethod: CheckoutFulfillmentMethod.pickup,
    lines: [
      CheckoutLine(
        menuItemId: 'pizza-1',
        name: 'Garden Pizza',
        quantity: 1,
        lineTotal: MenuMoney(amountMinor: 1400, currency: 'USD'),
        selectedOptions: ['Large'],
      ),
    ],
    totals: CheckoutTotals(
      subtotal: MenuMoney(amountMinor: 1400, currency: 'USD'),
      tax: MenuMoney(amountMinor: 112, currency: 'USD'),
      fees: MenuMoney(amountMinor: 50, currency: 'USD'),
      total: MenuMoney(amountMinor: 1562, currency: 'USD'),
    ),
  );

  testWidgets('reviews totals and starts hosted payment without card fields', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1200, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var starts = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: CheckoutScreen(
          checkout: checkout,
          onStartHostedPayment: () => starts++,
        ),
      ),
    );

    expect(find.text('Garden Pizza'), findsOneWidget);
    expect(find.text(r'$15.62'), findsOneWidget);
    expect(find.textContaining('does not collect or store'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);

    await tester.tap(find.text('Continue to secure payment'));
    expect(starts, 1);
  });

  testWidgets('blocks payment when server validation reports a problem', (
    tester,
  ) async {
    final invalidCheckout = CheckoutViewData(
      locationId: 'restaurant-1',
      locationName: 'Main Restaurant',
      fulfillmentMethod: CheckoutFulfillmentMethod.pickup,
      lines: checkout.lines,
      totals: checkout.totals,
      validationMessage: 'The selected pickup time is no longer available.',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: CheckoutScreen(
          checkout: invalidCheckout,
          onStartHostedPayment: () {},
        ),
      ),
    );

    expect(find.text(invalidCheckout.validationMessage!), findsOneWidget);
    final button = tester.widget<FilledButton>(find.byType(FilledButton));
    expect(button.onPressed, isNull);
  });
}
