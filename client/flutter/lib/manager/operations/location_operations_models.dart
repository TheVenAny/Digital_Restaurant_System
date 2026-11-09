enum ManagedLocationType { restaurant, foodTruck }

enum LocationServiceAvailability {
  open('open', 'Open'),
  closed('closed', 'Closed'),
  paused('paused', 'Paused'),
  unavailable('unavailable', 'Unavailable');

  const LocationServiceAvailability(this.wireName, this.label);

  final String wireName;
  final String label;
}

enum LocationServiceMode {
  dineIn('dine_in', 'Dine in'),
  pickup('pickup', 'Pickup'),
  delivery('delivery', 'Delivery');

  const LocationServiceMode(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class LocalTime {
  const LocalTime(this.hour, this.minute)
    : assert(hour >= 0 && hour < 24),
      assert(minute >= 0 && minute < 60);

  final int hour;
  final int minute;

  String get formatted {
    final period = hour >= 12 ? 'PM' : 'AM';
    final displayHour = hour % 12 == 0 ? 12 : hour % 12;
    return '$displayHour:${minute.toString().padLeft(2, '0')} $period';
  }

  String get wireValue =>
      '${hour.toString().padLeft(2, '0')}:${minute.toString().padLeft(2, '0')}';
}

final class DailyOperatingHours {
  const DailyOperatingHours({
    required this.day,
    required this.opensAt,
    required this.closesAt,
    this.closed = false,
  });

  final String day;
  final LocalTime opensAt;
  final LocalTime closesAt;
  final bool closed;

  DailyOperatingHours copyWith({
    LocalTime? opensAt,
    LocalTime? closesAt,
    bool? closed,
  }) {
    return DailyOperatingHours(
      day: day,
      opensAt: opensAt ?? this.opensAt,
      closesAt: closesAt ?? this.closesAt,
      closed: closed ?? this.closed,
    );
  }

  Map<String, Object?> toJson() => {
    'day': day,
    'closed': closed,
    if (!closed) 'opensAt': opensAt.wireValue,
    if (!closed) 'closesAt': closesAt.wireValue,
  };
}

final class LocationOperationsSnapshot {
  const LocationOperationsSnapshot({
    required this.locationId,
    required this.locationName,
    required this.locationType,
    required this.availability,
    required this.serviceModes,
    required this.hours,
    required this.maxConcurrentOrders,
  });

  final String locationId;
  final String locationName;
  final ManagedLocationType locationType;
  final LocationServiceAvailability availability;
  final Set<LocationServiceMode> serviceModes;
  final List<DailyOperatingHours> hours;
  final int maxConcurrentOrders;
}

final class LocationOperationsDraft {
  LocationOperationsDraft({
    required this.availability,
    required Set<LocationServiceMode> serviceModes,
    required List<DailyOperatingHours> hours,
    required this.maxConcurrentOrders,
  }) : serviceModes = Set.unmodifiable(serviceModes),
       hours = List.unmodifiable(hours) {
    if (serviceModes.isEmpty) {
      throw ArgumentError.value(
        serviceModes,
        'serviceModes',
        'must not be empty',
      );
    }
    if (maxConcurrentOrders < 1) {
      throw ArgumentError.value(
        maxConcurrentOrders,
        'maxConcurrentOrders',
        'must be positive',
      );
    }
  }

  final LocationServiceAvailability availability;
  final Set<LocationServiceMode> serviceModes;
  final List<DailyOperatingHours> hours;
  final int maxConcurrentOrders;

  Map<String, Object?> toJson() => {
    'serviceAvailability': availability.wireName,
    'serviceModes': serviceModes.map((mode) => mode.wireName).toList(),
    'hours': hours.map((day) => day.toJson()).toList(),
    'maxConcurrentOrders': maxConcurrentOrders,
  };
}

final class GeoCoordinates {
  const GeoCoordinates({required this.latitude, required this.longitude})
    : assert(latitude >= -90 && latitude <= 90),
      assert(longitude >= -180 && longitude <= 180);

  final double latitude;
  final double longitude;

  Map<String, Object?> toJson() => {
    'latitude': latitude,
    'longitude': longitude,
  };
}

final class TruckPositionSnapshot {
  const TruckPositionSnapshot({
    required this.locationId,
    required this.locationName,
    required this.coordinates,
    required this.availability,
    required this.lastUpdatedAt,
  });

  final String locationId;
  final String locationName;
  final GeoCoordinates coordinates;
  final LocationServiceAvailability availability;
  final DateTime lastUpdatedAt;

  bool isStaleAt(DateTime now) =>
      now.toUtc().difference(lastUpdatedAt.toUtc()) >
      const Duration(minutes: 15);
}

final class TruckPositionDraft {
  const TruckPositionDraft({
    required this.coordinates,
    required this.availability,
  });

  final GeoCoordinates coordinates;
  final LocationServiceAvailability availability;

  Map<String, Object?> toJson() => {
    'coordinates': coordinates.toJson(),
    'serviceAvailability': availability.wireName,
  };
}
