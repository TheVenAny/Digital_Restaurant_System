import 'package:digital_restaurant_system/customer/locations/locations.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a contract location and prevents stale truck ordering', () {
    final location = RestaurantLocation.fromJson({
      'id': 'truck-1',
      'name': 'North Campus Truck',
      'type': 'food_truck',
      'serviceAvailability': 'open',
      'coordinates': {'latitude': 41.5, 'longitude': -87.3},
      'locationUpdatedAt': '2026-11-02T15:00:00Z',
      'locationStale': true,
    });

    expect(location.type, RestaurantLocationType.foodTruck);
    expect(location.coordinates?.latitude, 41.5);
    expect(location.locationUpdatedAt, DateTime.utc(2026, 11, 2, 15));
    expect(location.canAcceptOrders, isFalse);
  });

  test('an open restaurant can accept orders', () {
    const location = RestaurantLocation(
      id: 'restaurant-1',
      name: 'Main Restaurant',
      type: RestaurantLocationType.restaurant,
      serviceAvailability: ServiceAvailability.open,
    );

    expect(location.canAcceptOrders, isTrue);
  });
}
