import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('discloses unknown nutrition and allergen information', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: NutritionDisclosureCard(
            disclosure: NutritionDisclosure(
              itemName: 'Seasonal soup',
              preferenceMatches: const ['Vegetarian'],
            ),
          ),
        ),
      ),
    );

    expect(
      find.text('Nutrition information is currently unknown.'),
      findsOneWidget,
    );
    expect(
      find.textContaining('Allergen information is currently unknown'),
      findsOneWidget,
    );
    expect(
      find.text('A preference match does not guarantee allergen safety.'),
      findsOneWidget,
    );
  });
}
