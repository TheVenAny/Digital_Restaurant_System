import 'package:digital_restaurant_system/manager/operations/operations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('warns about stale position and submits updated coordinates', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(900, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    TruckPositionDraft? submitted;
    var deviceRequests = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: TruckPositionScreen(
          position: TruckPositionSnapshot(
            locationId: 'truck-1',
            locationName: 'Truck One',
            coordinates: const GeoCoordinates(
              latitude: 40.42,
              longitude: -86.91,
            ),
            availability: LocationServiceAvailability.open,
            lastUpdatedAt: DateTime.utc(2026, 11, 4, 18),
          ),
          now: () => DateTime.utc(2026, 11, 4, 18, 20),
          onUseDevicePosition: () => deviceRequests++,
          onSave: (draft) => submitted = draft,
        ),
      ),
    );

    expect(find.textContaining('truck location is stale'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('truck-latitude')), '40.5');
    await tester.enterText(find.byKey(const Key('truck-longitude')), '-86.8');
    await tester.tap(find.text('Use device position'));
    await tester.tap(find.byKey(const Key('truck-availability')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Paused').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Update truck position'));

    expect(deviceRequests, 1);
    expect(submitted?.coordinates.latitude, 40.5);
    expect(submitted?.coordinates.longitude, -86.8);
    expect(submitted?.availability, LocationServiceAvailability.paused);
  });
}
