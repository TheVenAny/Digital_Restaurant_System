import 'package:digital_restaurant_system/customer/orders/orders.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses an authorized order response', () {
    final order = OrderTrackingViewData.fromJson({
      'id': 'order-123',
      'locationId': 'restaurant-1',
      'locationName': 'Main Restaurant',
      'fulfillmentMethod': 'pickup',
      'status': 'preparing',
      'paymentStatus': 'paid',
      'items': [
        {'menuItemId': 'pizza-1', 'quantity': 2, 'name': 'Garden Pizza'},
      ],
      'total': {'amountMinor': 2598, 'currency': 'USD'},
      'estimatedFulfillmentAt': '2026-11-02T19:30:00Z',
      'updatedAt': '2026-11-02T19:10:00Z',
    });

    expect(order.status, CustomerOrderStatus.preparing);
    expect(order.paymentStatus, CustomerPaymentStatus.paid);
    expect(order.items.single.displayName, 'Garden Pizza');
    expect(order.total.formatted, r'$25.98');
  });

  test('private access diagnostics redact the guest token', () {
    final access = PrivateOrderAccess(
      orderId: 'order-123',
      trackingAccessToken: 'very-secret-tracking-token',
    );

    expect(access.toString(), contains('<redacted>'));
    expect(access.toString(), isNot(contains('very-secret-tracking-token')));
  });
}
