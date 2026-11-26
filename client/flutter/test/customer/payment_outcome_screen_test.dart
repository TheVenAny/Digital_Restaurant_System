import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:digital_restaurant_system/customer/checkout/checkout.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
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
    var checks = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: HostedPaymentViewData(
            orderId: 'order-123',
            state: HostedPaymentState.requiresAction,
            redirectUri: redirect,
          ),
          onOpenHostedCheckout: (uri) => opened = uri,
          onCheckOrderStatus: () => checks++,
        ),
      ),
    );

    await tester.tap(find.text('Open secure payment'));
    expect(opened, redirect);
    await tester.tap(find.text('I completed payment — check status'));
    expect(checks, 1);
  });

  testWidgets('local test checkout submits in the app', (tester) async {
    var submissions = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: const HostedPaymentViewData(
            orderId: 'order-test',
            state: HostedPaymentState.requiresAction,
            localTestCheckout: true,
          ),
          onCompleteTestPayment: () => submissions++,
        ),
      ),
    );

    expect(find.text('Test checkout'), findsOneWidget);
    expect(find.text('Open secure payment'), findsNothing);
    await tester.tap(find.text('Complete test payment'));
    expect(submissions, 1);
  });

  testWidgets('confirmed payment alone enables private tracking', (
    tester,
  ) async {
    var tracks = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: const HostedPaymentViewData(
            orderId: 'order-paid',
            state: HostedPaymentState.paid,
          ),
          onTrackOrder: () => tracks++,
        ),
      ),
    );

    expect(find.text('Payment confirmed'), findsOneWidget);
    await tester.tap(find.text('Track order'));
    expect(tracks, 1);
  });

  testWidgets('shows only the server-confirmed reward-adjusted total', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: PaymentOutcomeScreen(
          payment: const HostedPaymentViewData(
            orderId: 'order-reward',
            state: HostedPaymentState.requiresAction,
          ),
          rewardSummary: const RewardAdjustedOrderSummary(
            orderId: 'order-reward',
            subtotal: MenuMoney(amountMinor: 2500, currency: 'USD'),
            rewardDiscount: MenuMoney(amountMinor: 500, currency: 'USD'),
            total: MenuMoney(amountMinor: 2000, currency: 'USD'),
            appliedRewardId: 'reward-1',
          ),
        ),
      ),
    );

    expect(find.text(r'$25.00'), findsOneWidget);
    expect(find.text(r'-$5.00'), findsOneWidget);
    expect(find.text(r'$20.00'), findsOneWidget);
  });
}
