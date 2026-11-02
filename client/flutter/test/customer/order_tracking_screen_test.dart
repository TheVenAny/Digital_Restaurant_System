import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/customer/orders/orders.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows private order progress without exposing its token', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final access = PrivateOrderAccess(
      orderId: 'order-123',
      trackingAccessToken: 'very-secret-tracking-token',
    );
    final order = OrderTrackingViewData(
      id: 'order-123',
      locationId: 'restaurant-1',
      locationName: 'Main Restaurant',
      fulfillmentMethod: TrackedFulfillmentMethod.pickup,
      status: CustomerOrderStatus.preparing,
      paymentStatus: CustomerPaymentStatus.paid,
      items: const [
        TrackedOrderLine(
          menuItemId: 'pizza-1',
          quantity: 1,
          name: 'Garden Pizza',
        ),
      ],
      total: const MenuMoney(amountMinor: 1299, currency: 'USD'),
      estimatedFulfillmentAt: DateTime.utc(2026, 11, 2, 19, 30),
      updatedAt: DateTime.utc(2026, 11, 2, 19, 10),
    );
    var refreshes = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: PrivateOrderTrackingScreen(
          access: access,
          order: order,
          onRefresh: () => refreshes++,
        ),
      ),
    );

    expect(find.text('Preparing'), findsWidgets);
    expect(find.text('Garden Pizza'), findsOneWidget);
    expect(find.text(r'$12.99'), findsOneWidget);
    expect(
      find.textContaining('Private tracker for order order-123'),
      findsOneWidget,
    );
    expect(find.textContaining('very-secret-tracking-token'), findsNothing);

    await tester.tap(find.byTooltip('Refresh order status'));
    expect(refreshes, 1);
  });
}
