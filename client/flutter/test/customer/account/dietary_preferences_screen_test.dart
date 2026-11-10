import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('saves preferences without presenting them as allergen safety', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    CustomerPreferenceDraft? submitted;

    await tester.pumpWidget(
      MaterialApp(
        home: DietaryPreferencesScreen(
          preferences: CustomerPreferenceSnapshot(
            dietaryPreferences: const {DietaryPreference.vegetarian},
          ),
          onSave: (draft) => submitted = draft,
        ),
      ),
    );

    expect(
      find.text('Preferences are not an allergen-safety guarantee'),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const Key('preference-vegan')));
    await tester.ensureVisible(find.byKey(const Key('save-preferences')));
    await tester.tap(find.byKey(const Key('save-preferences')));

    expect(
      submitted?.dietaryPreferences,
      containsAll([DietaryPreference.vegetarian, DietaryPreference.vegan]),
    );
  });
}
