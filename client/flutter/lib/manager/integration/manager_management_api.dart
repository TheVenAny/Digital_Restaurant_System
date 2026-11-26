import '../../customer/menu/menu_models.dart';
import '../../shared/data/data.dart';
import '../operations/location_operations_models.dart';
import 'manager_management_models.dart';

final class ManagerManagementApi implements ManagerOperationsGateway {
  const ManagerManagementApi(this._client);

  final RestClient _client;

  /// The current API contract has no separate manager operations read route.
  /// An empty partial update returns the authorized server snapshot without
  /// changing any operation fields.
  Future<LocationOperationsSnapshot> loadOperations(String locationId) {
    return _translateAccess(() async {
      final response = await _client.patch<LocationOperationsSnapshot>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/operations',
        body: const <String, Object?>{},
        decode: (json) => _decodeOperations(_object(json, 'operations')),
      );
      return response.data;
    });
  }

  Future<List<ManagedMenuItem>> loadMenu(String locationId) {
    return _translateAccess(() async {
      final response = await _client.get<List<ManagedMenuItem>>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/menu',
        decode: (json) => _decodeList(json, _decodeMenuItem),
      );
      return response.data;
    });
  }

  Future<List<ManagedMenuItem>> saveMenu(
    String locationId,
    List<ManagedMenuItem> items,
  ) {
    if (items.isEmpty) {
      throw ArgumentError.value(items, 'items', 'must not be empty');
    }
    return _translateAccess(() async {
      final response = await _client.put<List<ManagedMenuItem>>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/menu',
        body: [for (final item in items) item.toJson()],
        decode: (json) => _decodeList(json, _decodeMenuItem),
      );
      return response.data;
    });
  }

  Future<List<StaffLocationAssignment>> updateStaffAccess({
    required String staffId,
    required String locationId,
    required String role,
    required bool granted,
  }) {
    final normalizedStaffId = staffId.trim();
    final normalizedRole = role.trim();
    if (normalizedStaffId.isEmpty) {
      throw ArgumentError.value(staffId, 'staffId', 'must not be empty');
    }
    if (granted && normalizedRole.isEmpty) {
      throw ArgumentError.value(role, 'role', 'must not be empty');
    }
    return _translateAccess(() async {
      final response = await _client.put<List<StaffLocationAssignment>>(
        '/manager/staff/${Uri.encodeComponent(normalizedStaffId)}/locations',
        body: [
          {
            'locationId': locationId,
            'role': normalizedRole,
            'revoked': !granted,
          },
        ],
        decode: (json) => _decodeList(json, _decodeAssignment),
      );
      return response.data;
    });
  }

  @override
  Future<void> updateLocationOperations(
    String locationId,
    LocationOperationsDraft draft,
  ) {
    return _translateAccess(() async {
      await _client.patch<Object?>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/operations',
        body: draft.toJson(),
        decode: (json) => json,
      );
    });
  }

  @override
  Future<void> updateTruckPosition(
    String locationId,
    TruckPositionDraft draft,
  ) {
    return _translateAccess(() async {
      await _client.put<Object?>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/position',
        body: draft.toJson(),
        decode: (json) => json,
      );
    });
  }

  @override
  Future<ManagedLocationLiveState> getManagedLocation(String locationId) {
    return _translateAccess(() async {
      final response = await _client.get<List<ManagedLocationLiveState>>(
        '/locations',
        decode: (json) => _decodeList(json, _decodeManagedLocation),
      );
      return response.data.firstWhere(
        (location) => location.locationId == locationId,
        orElse: () => throw const FormatException(
          'Assigned location was not returned by the API',
        ),
      );
    });
  }

  Future<T> _translateAccess<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on ApiHttpException catch (error) {
      if (error.statusCode == 401 || error.statusCode == 403) {
        throw OperationalAccessDeniedException(error.message);
      }
      rethrow;
    }
  }

  static LocationOperationsSnapshot _decodeOperations(
    Map<String, Object?> json,
  ) {
    final type = _string(json, 'type');
    final modes = json['serviceModes'];
    return LocationOperationsSnapshot(
      locationId: _string(json, 'id'),
      locationName: _string(json, 'name'),
      locationType: switch (type) {
        'restaurant' => ManagedLocationType.restaurant,
        'food_truck' => ManagedLocationType.foodTruck,
        _ => throw FormatException('Unknown location type: $type'),
      },
      availability: _availability(_string(json, 'serviceAvailability')),
      serviceModes: modes is List
          ? modes.whereType<String>().map(_serviceMode).toSet()
          : const {LocationServiceMode.pickup},
      hours: _decodeHours(json['hours']),
      maxConcurrentOrders: json['capacityPerSlot'] is int
          ? json['capacityPerSlot']! as int
          : 1,
    );
  }

  static List<DailyOperatingHours> _decodeHours(Object? value) {
    const days = [
      'monday',
      'tuesday',
      'wednesday',
      'thursday',
      'friday',
      'saturday',
      'sunday',
    ];
    final hours = value is Map ? Map<String, Object?>.from(value) : const {};
    return [
      for (final day in days)
        if (hours[day] is List && (hours[day]! as List).isNotEmpty)
          DailyOperatingHours(
            day: day,
            opensAt: _time(
              _string(
                _object((hours[day]! as List).first, '$day hours'),
                'open',
              ),
            ),
            closesAt: _time(
              _string(
                _object((hours[day]! as List).first, '$day hours'),
                'close',
              ),
            ),
          )
        else
          DailyOperatingHours(
            day: day,
            opensAt: const LocalTime(9, 0),
            closesAt: const LocalTime(17, 0),
            closed: true,
          ),
    ];
  }

  static LocalTime _time(String value) {
    final parts = value.split(':');
    if (parts.length < 2) throw FormatException('Invalid time: $value');
    final hour = int.tryParse(parts[0]);
    final minute = int.tryParse(parts[1]);
    if (hour == null || minute == null || hour > 23 || minute > 59) {
      throw FormatException('Invalid time: $value');
    }
    return LocalTime(hour, minute);
  }

  static ManagedMenuItem _decodeMenuItem(Map<String, Object?> json) =>
      ManagedMenuItem(item: CustomerMenuItem.fromJson(json));

  static StaffLocationAssignment _decodeAssignment(Map<String, Object?> json) =>
      StaffLocationAssignment(
        locationId: _string(json, 'locationId'),
        role: _string(json, 'role'),
        grantedAt: _optionalDate(json['grantedAt']),
        revokedAt: _optionalDate(json['revokedAt']),
      );

  static ManagedLocationLiveState _decodeManagedLocation(
    Map<String, Object?> json,
  ) {
    final coordinates = json['coordinates'];
    final type = _string(json, 'type');
    return ManagedLocationLiveState(
      locationId: _string(json, 'id'),
      locationName: _string(json, 'name'),
      locationType: type == 'food_truck'
          ? ManagedLocationType.foodTruck
          : ManagedLocationType.restaurant,
      availability: _availability(_string(json, 'serviceAvailability')),
      coordinates: coordinates is Map
          ? GeoCoordinates(
              latitude: _number(coordinates, 'latitude'),
              longitude: _number(coordinates, 'longitude'),
            )
          : null,
      locationUpdatedAt: _optionalDate(json['locationUpdatedAt']),
      locationStale: json['locationStale'] == true,
    );
  }

  static LocationServiceAvailability _availability(String value) =>
      LocationServiceAvailability.values.firstWhere(
        (candidate) => candidate.wireName == value,
        orElse: () => throw FormatException('Unknown availability: $value'),
      );

  static LocationServiceMode _serviceMode(String value) =>
      LocationServiceMode.values.firstWhere(
        (candidate) => candidate.wireName == value,
        orElse: () => throw FormatException('Unknown service mode: $value'),
      );

  static List<T> _decodeList<T>(
    Object? json,
    T Function(Map<String, Object?> json) decode,
  ) {
    if (json is! List) throw const FormatException('Expected a list');
    return json
        .map((item) => decode(_object(item, 'list item')))
        .toList(growable: false);
  }

  static Map<String, Object?> _object(Object? value, String name) {
    if (value is! Map) throw FormatException('Invalid $name');
    return Map<String, Object?>.from(value);
  }

  static String _string(Map<Object?, Object?> json, String key) {
    final value = json[key];
    if (value is! String || value.isEmpty) {
      throw FormatException('Invalid $key');
    }
    return value;
  }

  static double _number(Map<Object?, Object?> json, String key) {
    final value = json[key];
    if (value is! num) throw FormatException('Invalid $key');
    return value.toDouble();
  }

  static DateTime? _optionalDate(Object? value) =>
      value is String ? DateTime.tryParse(value)?.toUtc() : null;
}
