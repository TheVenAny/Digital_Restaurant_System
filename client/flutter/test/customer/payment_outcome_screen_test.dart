import 'package:digital_restaurant_system/customer/checkout/checkout.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('uncertain payment directs customer to check instead of retry', (
    tester,
  ) async {
    var checks = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: const HostedPaymentViewData(
            orderId: 'order-123',
            state: HostedPaymentState.unknown,
          ),
          onCheckOrderStatus: () => checks++,
          onRetryPayment: () => fail('uncertain payment must not be retried'),
        ),
      ),
    );

    expect(find.text('Payment result is uncertain'), findsOneWidget);
    expect(
      find.textContaining('Do not submit another payment'),
      findsOneWidget,
    );
    expect(find.text('Try payment again'), findsNothing);
    await tester.tap(find.text('Check order status'));
    expect(checks, 1);
  });

  testWidgets('opens only the supplied hosted checkout URI', (tester) async {
    final redirect = Uri.parse('https://payments.example.test/session/123');
    Uri? opened;
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: HostedPaymentViewData(
            orderId: 'order-123',
            state: HostedPaymentState.requiresAction,
            redirectUri: redirect,
          ),
          onOpenHostedCheckout: (uri) => opened = uri,
        ),
      ),
    );

    await tester.tap(find.text('Open secure payment'));
    expect(opened, redirect);
  });
}
