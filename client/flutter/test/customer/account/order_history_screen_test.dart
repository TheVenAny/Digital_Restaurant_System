import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows account order history and opens a selected order', (
    tester,
  ) async {
    AccountOrderSummary? selected;
    final order = AccountOrderSummary(
      id: 'order-42',
      locationName: 'Main Restaurant',
      placedAt: DateTime.utc(2026, 11, 8),
      statusLabel: 'Fulfilled',
      total: const MenuMoney(amountMinor: 1845, currency: 'USD'),
      itemNames: const ['Garden Pizza', 'Tea'],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: OrderHistoryScreen(
          orders: [order],
          onSelectOrder: (value) => selected = value,
        ),
      ),
    );

    expect(find.text('Main Restaurant'), findsOneWidget);
    expect(find.text(r'$18.45'), findsOneWidget);
    expect(find.textContaining('Garden Pizza, Tea'), findsOneWidget);
    await tester.tap(find.byKey(const Key('history-order-42')));
    expect(selected?.id, 'order-42');
  });
}
