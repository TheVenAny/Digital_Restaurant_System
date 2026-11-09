import 'package:digital_restaurant_system/manager/operations/operations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('updates service modes, capacity, and operating hours', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1200, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    LocationOperationsDraft? submitted;

    await tester.pumpWidget(
      MaterialApp(
        home: LocationOperationsScreen(
          operations: LocationOperationsSnapshot(
            locationId: 'restaurant-1',
            locationName: 'Main Restaurant',
            locationType: ManagedLocationType.restaurant,
            availability: LocationServiceAvailability.open,
            serviceModes: const {
              LocationServiceMode.dineIn,
              LocationServiceMode.pickup,
            },
            hours: const [
              DailyOperatingHours(
                day: 'Monday',
                opensAt: LocalTime(9, 0),
                closesAt: LocalTime(21, 0),
              ),
            ],
            maxConcurrentOrders: 20,
          ),
          onSave: (draft) => submitted = draft,
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('service-mode-delivery')));
    await tester.enterText(find.byKey(const Key('order-capacity')), '30');
    final save = find.text('Save location operations');
    await tester.ensureVisible(save);
    await tester.tap(save);

    expect(submitted?.serviceModes, contains(LocationServiceMode.delivery));
    expect(submitted?.maxConcurrentOrders, 30);
    expect(submitted?.hours.single.day, 'Monday');
  });
}
