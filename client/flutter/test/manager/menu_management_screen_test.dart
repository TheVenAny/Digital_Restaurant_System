import 'package:digital_restaurant_system/customer/menu/menu_models.dart';
import 'package:digital_restaurant_system/manager/integration/integration.dart';
import 'package:digital_restaurant_system/manager/operations/operations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('availability label follows the switch and saved value', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    List<ManagedMenuItem>? saved;

    await tester.pumpWidget(
      MaterialApp(
        home: MenuManagementScreen(
          locationName: 'Main Street',
          items: const [
            ManagedMenuItem(
              item: CustomerMenuItem(
                id: 'burger',
                name: 'Burger',
                price: MenuMoney(amountMinor: 1200, currency: 'USD'),
                available: true,
              ),
            ),
            ManagedMenuItem(
              item: CustomerMenuItem(
                id: 'salad',
                name: 'Salad',
                price: MenuMoney(amountMinor: 800, currency: 'USD'),
                available: false,
              ),
            ),
          ],
          onSave: (items) async => saved = items,
        ),
      ),
    );

    expect(find.text('Available at this location'), findsOneWidget);
    expect(find.text('Unavailable at this location'), findsOneWidget);

    await tester.tap(find.byKey(const Key('menu-available-salad')));
    await tester.pump();

    expect(find.text('Available at this location'), findsNWidgets(2));
    expect(find.text('Unavailable at this location'), findsNothing);

    final save = find.byKey(const Key('save-manager-menu'));
    await tester.ensureVisible(save);
    await tester.tap(save);
    await tester.pump();

    expect(saved, isNotNull);
    expect(saved!.first.item.available, isTrue);
    expect(saved!.last.item.available, isTrue);
  });
}
