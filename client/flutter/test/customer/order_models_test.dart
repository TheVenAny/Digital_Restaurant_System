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
    expect(order.items.single.prepSteps, isEmpty);
    expect(order.total.formatted, r'$25.98');
  });

  test('parses per-meal prep steps with their estimated times', () {
    final order = OrderTrackingViewData.fromJson({
      'id': 'order-456',
      'locationId': 'restaurant-1',
      'fulfillmentMethod': 'pickup',
      'status': 'preparing',
      'items': [
        {
          'menuItemId': 'pizza-1',
          'quantity': 1,
          'name': 'Garden Pizza',
          'prepStatus': 'in_progress',
          'prepSteps': [
            {
              'step': 'Gathering ingredients',
              'sequence': 0,
              'estimatedMinutes': 3,
              'startedAt': '2026-11-02T19:00:00Z',
              'estimatedCompletionAt': '2026-11-02T19:03:00Z',
              'status': 'completed',
            },
            {
              'step': 'Preparing meal',
              'sequence': 1,
              'estimatedMinutes': 11,
              'startedAt': '2026-11-02T19:03:00Z',
              'estimatedCompletionAt': '2026-11-02T19:14:00Z',
              'status': 'in_progress',
            },
            {
              'step': 'Finishing up',
              'sequence': 2,
              'estimatedMinutes': 4,
              'startedAt': '2026-11-02T19:14:00Z',
              'estimatedCompletionAt': '2026-11-02T19:18:00Z',
              'status': 'pending',
            },
            {
              'step': 'Packaging meal',
              'sequence': 3,
              'estimatedMinutes': 2,
              'startedAt': '2026-11-02T19:18:00Z',
              'estimatedCompletionAt': '2026-11-02T19:20:00Z',
              'status': 'pending',
            },
          ],
        },
      ],
      'total': {'amountMinor': 1299, 'currency': 'USD'},
      'updatedAt': '2026-11-02T19:10:00Z',
    });

    final meal = order.items.single;
    expect(meal.prepStatus, MealPrepStepStatus.inProgress);
    expect(meal.prepSteps, hasLength(4));
    expect(meal.prepSteps.map((step) => step.step), [
      'Gathering ingredients',
      'Preparing meal',
      'Finishing up',
      'Packaging meal',
    ]);
    expect(meal.prepSteps[1].estimatedMinutes, 11);
    expect(meal.prepSteps[1].status, MealPrepStepStatus.inProgress);
    expect(
      meal.prepSteps[1].estimatedCompletionAt,
      DateTime.utc(2026, 11, 2, 19, 14),
    );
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
