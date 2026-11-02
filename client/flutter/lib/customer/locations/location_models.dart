enum RestaurantLocationType {
  restaurant('restaurant', 'Restaurant'),
  foodTruck('food_truck', 'Food truck');

  const RestaurantLocationType(this.wireName, this.label);

  final String wireName;
  final String label;

  static RestaurantLocationType fromWireName(String value) {
    return values.firstWhere(
      (type) => type.wireName == value,
      orElse: () => throw FormatException('Unknown location type: $value'),
    );
  }
}

enum ServiceAvailability {
  open('open', 'Open'),
  closed('closed', 'Closed'),
  paused('paused', 'Ordering paused'),
  unavailable('unavailable', 'Unavailable');

  const ServiceAvailability(this.wireName, this.label);

  final String wireName;
  final String label;

  static ServiceAvailability fromWireName(String value) {
    return values.firstWhere(
      (availability) => availability.wireName == value,
      orElse: () =>
          throw FormatException('Unknown service availability: $value'),
    );
  }
}

final class Coordinates {
  const Coordinates({required this.latitude, required this.longitude});

  factory Coordinates.fromJson(Map<String, Object?> json) {
    final latitude = json['latitude'];
    final longitude = json['longitude'];
    if (latitude is! num || longitude is! num) {
      throw const FormatException('Invalid location coordinates');
    }
    if (latitude < -90 || latitude > 90) {
      throw const FormatException('Latitude is outside the valid range');
    }
    if (longitude < -180 || longitude > 180) {
      throw const FormatException('Longitude is outside the valid range');
    }
    return Coordinates(
      latitude: latitude.toDouble(),
      longitude: longitude.toDouble(),
    );
  }

  final double latitude;
  final double longitude;
}

/// Customer-visible location data from `GET /locations`.
final class RestaurantLocation {
  const RestaurantLocation({
    required this.id,
    required this.name,
    required this.type,
    required this.serviceAvailability,
    this.coordinates,
    this.locationUpdatedAt,
    this.locationStale = false,
  });

  factory RestaurantLocation.fromJson(Map<String, Object?> json) {
    final id = json['id'];
    final name = json['name'];
    final type = json['type'];
    final availability = json['serviceAvailability'];
    if (id is! String || id.isEmpty || name is! String || name.isEmpty) {
      throw const FormatException('Invalid location identity');
    }
    if (type is! String || availability is! String) {
      throw const FormatException('Invalid location type or availability');
    }

    final coordinatesValue = json['coordinates'];
    final updatedAtValue = json['locationUpdatedAt'];
    final updatedAt = switch (updatedAtValue) {
      null => null,
      String value => DateTime.tryParse(value)?.toUtc(),
      _ => null,
    };
    if (updatedAtValue != null && updatedAt == null) {
      throw const FormatException('Invalid location update timestamp');
    }

    return RestaurantLocation(
      id: id,
      name: name,
      type: RestaurantLocationType.fromWireName(type),
      serviceAvailability: ServiceAvailability.fromWireName(availability),
      coordinates: coordinatesValue is Map
          ? Coordinates.fromJson(Map<String, Object?>.from(coordinatesValue))
          : null,
      locationUpdatedAt: updatedAt,
      locationStale: json['locationStale'] == true,
    );
  }

  final String id;
  final String name;
  final RestaurantLocationType type;
  final ServiceAvailability serviceAvailability;
  final Coordinates? coordinates;
  final DateTime? locationUpdatedAt;
  final bool locationStale;

  /// Stale truck positions must not be presented as confirmed for ordering.
  bool get canAcceptOrders {
    return serviceAvailability == ServiceAvailability.open &&
        !(type == RestaurantLocationType.foodTruck && locationStale);
  }
}
