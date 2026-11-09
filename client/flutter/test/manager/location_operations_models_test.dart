import 'package:digital_restaurant_system/manager/operations/operations.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('marks truck coordinates stale only after fifteen minutes', () {
    final position = TruckPositionSnapshot(
      locationId: 'truck-1',
      locationName: 'Truck One',
      coordinates: const GeoCoordinates(latitude: 40.42, longitude: -86.91),
      availability: LocationServiceAvailability.open,
      lastUpdatedAt: DateTime.utc(2026, 11, 4, 18),
    );

    expect(position.isStaleAt(DateTime.utc(2026, 11, 4, 18, 15)), isFalse);
    expect(position.isStaleAt(DateTime.utc(2026, 11, 4, 18, 15, 1)), isTrue);
  });

  test('builds the truck-position contract payload', () {
    const draft = TruckPositionDraft(
      coordinates: GeoCoordinates(latitude: 40.42, longitude: -86.91),
      availability: LocationServiceAvailability.paused,
    );

    expect(draft.toJson(), {
      'coordinates': {'latitude': 40.42, 'longitude': -86.91},
      'serviceAvailability': 'paused',
    });
  });
}
