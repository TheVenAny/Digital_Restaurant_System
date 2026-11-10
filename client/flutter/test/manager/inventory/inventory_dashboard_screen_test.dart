import 'package:digital_restaurant_system/manager/inventory/inventory.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows location-scoped balances and filters low stock', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    InventoryBalanceSnapshot? selected;
    final now = DateTime.utc(2026, 11, 9);

    await tester.pumpWidget(
      MaterialApp(
        home: InventoryDashboardScreen(
          locationId: 'restaurant-1',
          locationName: 'Main Restaurant',
          balances: [
            InventoryBalanceSnapshot(
              ingredientId: 'tomato',
              ingredientName: 'Tomatoes',
              locationId: 'restaurant-1',
              locationName: 'Main Restaurant',
              quantity: 2,
              unit: 'lb',
              lowStockThreshold: 5,
              updatedAt: now,
            ),
            InventoryBalanceSnapshot(
              ingredientId: 'cheese',
              ingredientName: 'Cheese',
              locationId: 'restaurant-1',
              locationName: 'Main Restaurant',
              quantity: 12,
              unit: 'lb',
              lowStockThreshold: 4,
              updatedAt: now,
            ),
            InventoryBalanceSnapshot(
              ingredientId: 'flour',
              ingredientName: 'Truck flour',
              locationId: 'truck-1',
              locationName: 'North Truck',
              quantity: 1,
              unit: 'bag',
              lowStockThreshold: 3,
              updatedAt: now,
            ),
          ],
          onAdjust: (balance) => selected = balance,
        ),
      ),
    );

    expect(find.text('1 low-stock ingredient'), findsOneWidget);
    expect(find.text('Tomatoes'), findsOneWidget);
    expect(find.text('Cheese'), findsOneWidget);
    expect(find.text('Truck flour'), findsNothing);

    await tester.tap(find.text('Record change').first);
    expect(selected?.ingredientId, 'tomato');

    await tester.tap(find.byKey(const Key('low-stock-only')));
    await tester.pump();
    expect(find.text('Tomatoes'), findsOneWidget);
    expect(find.text('Cheese'), findsNothing);
  });
}
