import 'package:digital_restaurant_system/customer/customer.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const restaurant = RestaurantLocation(
    id: 'restaurant-1',
    name: 'Main Restaurant',
    type: RestaurantLocationType.restaurant,
    serviceAvailability: ServiceAvailability.open,
  );
  const unavailableTruck = RestaurantLocation(
    id: 'truck-1',
    name: 'Campus Food Truck',
    type: RestaurantLocationType.foodTruck,
    serviceAvailability: ServiceAvailability.open,
    locationStale: true,
  );
  const menuItem = CustomerMenuItem(
    id: 'pizza-1',
    name: 'Garden Pizza',
    description: 'Roasted vegetables and mozzarella',
    price: MenuMoney(amountMinor: 1299, currency: 'USD'),
    available: true,
    dietaryAttributes: ['Vegetarian'],
    options: [
      MenuOptionGroup(
        id: 'size',
        name: 'Size',
        required: true,
        minSelections: 1,
        choices: [
          MenuOptionChoice(id: 'small', name: 'Small'),
          MenuOptionChoice(
            id: 'large',
            name: 'Large',
            priceAdjustment: MenuMoney(amountMinor: 200, currency: 'USD'),
          ),
        ],
      ),
    ],
  );

  testWidgets('selects a location and shows its menu disclosures', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1200, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(
      const MaterialApp(
        home: CustomerBrowseFlow(
          locations: [restaurant],
          menusByLocationId: {
            'restaurant-1': [menuItem],
          },
        ),
      ),
    );

    expect(find.text('Choose a location'), findsOneWidget);
    await tester.tap(find.text('Main Restaurant'));
    await tester.pumpAndSettle();

    expect(find.text('Browse menu'), findsOneWidget);
    expect(find.text('Garden Pizza'), findsOneWidget);
    expect(find.text(r'$12.99'), findsOneWidget);
    expect(find.text('Vegetarian'), findsOneWidget);
    expect(
      find.textContaining('Size (required): Small, Large'),
      findsOneWidget,
    );
    expect(
      find.text('Nutrition information is not available for this item.'),
      findsOneWidget,
    );
    expect(
      find.text(
        'Allergen information is not available. Ask staff before ordering.',
      ),
      findsOneWidget,
    );
    expect(
      find.textContaining('not an allergen-free guarantee'),
      findsOneWidget,
    );
  });

  testWidgets('allows menu browsing when a truck position is stale', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: CustomerBrowseFlow(
          locations: [unavailableTruck],
          menusByLocationId: {
            'truck-1': [menuItem],
          },
        ),
      ),
    );

    expect(find.text('Location update is stale'), findsOneWidget);
    expect(find.text('Ordering unavailable'), findsOneWidget);
    await tester.tap(find.text('Campus Food Truck'));
    await tester.pumpAndSettle();
    expect(find.text('Browse menu'), findsOneWidget);
    expect(find.text('Garden Pizza'), findsOneWidget);
    expect(
      find.textContaining('Ordering is currently unavailable'),
      findsOneWidget,
    );
    expect(find.textContaining('still browse the menu'), findsOneWidget);
  });
}
