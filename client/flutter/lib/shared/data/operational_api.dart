import '../../customer/menu/menu_models.dart';
import '../../manager/operations/location_operations_models.dart';
import '../../staff/orders/staff_order_models.dart';
import '../../staff/service/table_service_models.dart';
import 'rest_client.dart';

final class OperationalAccessDeniedException implements Exception {
  const OperationalAccessDeniedException(this.message);

  final String message;

  @override
  String toString() => 'OperationalAccessDeniedException: $message';
}

final class ManagedLocationLiveState {
  const ManagedLocationLiveState({
    required this.locationId,
    required this.locationName,
    required this.locationType,
    required this.availability,
    this.coordinates,
    this.locationUpdatedAt,
    this.locationStale = false,
  });

  final String locationId;
  final String locationName;
  final ManagedLocationType locationType;
  final LocationServiceAvailability availability;
  final GeoCoordinates? coordinates;
  final DateTime? locationUpdatedAt;
  final bool locationStale;
}

abstract interface class StaffOperationsGateway {
  Future<List<StaffQueueOrder>> getStaffQueue(String locationId);
  Future<StaffQueueOrder> updateOrderStatus(
    String orderId,
    StaffStatusUpdateDraft draft,
  );
  Future<void> createStaffOrder(
    StaffEnteredOrderDraft draft, {
    required String idempotencyKey,
  });
  Future<List<StaffServiceRequest>> getServiceRequests(String locationId);
  Future<void> updateServiceRequest(StaffServiceRequestUpdate update);
}

abstract interface class ManagerOperationsGateway {
  Future<void> updateLocationOperations(
    String locationId,
    LocationOperationsDraft draft,
  );
  Future<void> updateTruckPosition(String locationId, TruckPositionDraft draft);
  Future<ManagedLocationLiveState> getManagedLocation(String locationId);
}

/// Contract-aligned REST gateway for the T039 operational workflows.
final class OperationalApi
    implements StaffOperationsGateway, ManagerOperationsGateway {
  const OperationalApi(this._client);

  final RestClient _client;

  @override
  Future<List<StaffQueueOrder>> getStaffQueue(String locationId) async {
    return _translateAccess(() async {
      final response = await _client.get<List<StaffQueueOrder>>(
        '/staff/queue',
        queryParameters: {'locationId': locationId},
        decode: (json) => _decodeList(json, _decodeOrder),
      );
      return response.data;
    });
  }

  @override
  Future<StaffQueueOrder> updateOrderStatus(
    String orderId,
    StaffStatusUpdateDraft draft,
  ) async {
    return _translateAccess(() async {
      final response = await _client.post<StaffQueueOrder>(
        '/staff/orders/${Uri.encodeComponent(orderId)}/status',
        body: draft.toJson(),
        decode: (json) => _decodeOrder(_object(json, 'order')),
      );
      return response.data;
    });
  }

  @override
  Future<void> createStaffOrder(
    StaffEnteredOrderDraft draft, {
    required String idempotencyKey,
  }) async {
    if (idempotencyKey.length < 16 || idempotencyKey.length > 128) {
      throw ArgumentError.value(
        idempotencyKey,
        'idempotencyKey',
        'must contain 16 to 128 characters',
      );
    }
    await _translateAccess(() async {
      await _client.post<Object?>(
        '/staff/orders',
        body: draft.toJson(),
        headers: {'Idempotency-Key': idempotencyKey},
        decode: (json) => json,
      );
    });
  }

  @override
  Future<List<StaffServiceRequest>> getServiceRequests(
    String locationId,
  ) async {
    return _translateAccess(() async {
      final response = await _client.get<List<StaffServiceRequest>>(
        '/staff/service-requests',
        queryParameters: {'locationId': locationId},
        decode: (json) => _decodeList(json, _decodeServiceRequest),
      );
      return response.data;
    });
  }

  @override
  Future<void> updateServiceRequest(StaffServiceRequestUpdate update) async {
    await _translateAccess(() async {
      await _client.patch<Object?>(
        '/staff/service-requests/${Uri.encodeComponent(update.requestId)}',
        body: update.toJson(),
        decode: (json) => json,
      );
    });
  }

  @override
  Future<void> updateLocationOperations(
    String locationId,
    LocationOperationsDraft draft,
  ) async {
    await _translateAccess(() async {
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
  ) async {
    await _translateAccess(() async {
      await _client.put<Object?>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/position',
        body: draft.toJson(),
        decode: (json) => json,
      );
    });
  }

  @override
  Future<ManagedLocationLiveState> getManagedLocation(String locationId) async {
    return _translateAccess(() async {
      final response = await _client.get<List<ManagedLocationLiveState>>(
        '/locations',
        decode: (json) => _decodeList(json, _decodeManagedLocation),
      );
      return response.data.firstWhere(
        (location) => location.locationId == locationId,
        orElse: () => throw const FormatException(
          'Authorized location was missing from the location response',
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

  static List<T> _decodeList<T>(
    Object? json,
    T Function(Map<String, Object?> json) decode,
  ) {
    if (json is! List) throw const FormatException('Expected a list');
    return json
        .map((item) => decode(_object(item, 'list item')))
        .toList(growable: false);
  }

  static StaffQueueOrder _decodeOrder(Map<String, Object?> json) {
    final id = _string(json, 'id');
    final locationId = _string(json, 'locationId');
    final items = json['items'];
    final total = json['total'];
    if (items is! List || total is! Map) {
      throw const FormatException('Invalid staff order lines or total');
    }
    return StaffQueueOrder(
      id: id,
      locationId: locationId,
      fulfillmentMethod: StaffFulfillmentMethod.fromWireName(
        _string(json, 'fulfillmentMethod'),
      ),
      status: StaffOrderStatus.fromWireName(_string(json, 'status')),
      lines: items
          .map((item) {
            final line = _object(item, 'order line');
            final menuItemId = _string(line, 'menuItemId');
            final quantity = line['quantity'];
            if (quantity is! int || quantity < 1 || quantity > 50) {
              throw const FormatException('Invalid order line quantity');
            }
            return StaffOrderLine(
              menuItemId: menuItemId,
              name: line['name'] is String
                  ? line['name']! as String
                  : menuItemId,
              quantity: quantity,
              optionIds: _stringList(line['optionIds']),
              optionLabels: _stringList(line['optionLabels']),
              notes: line['notes'] as String?,
            );
          })
          .toList(growable: false),
      total: MenuMoney.fromJson(Map<String, Object?>.from(total)),
      updatedAt: _dateTime(json, 'updatedAt'),
      estimatedFulfillmentAt: _optionalDateTime(
        json['estimatedFulfillmentAt'],
        'estimatedFulfillmentAt',
      ),
      tableLabel: json['tableLabel'] as String?,
    );
  }

  static StaffServiceRequest _decodeServiceRequest(Map<String, Object?> json) {
    final type = _string(json, 'requestType');
    final status = _string(json, 'status');
    return StaffServiceRequest(
      id: _string(json, 'id'),
      tableId: _string(json, 'tableId'),
      tableLabel: json['tableLabel'] is String
          ? json['tableLabel']! as String
          : _string(json, 'tableId'),
      type: StaffServiceRequestType.values.firstWhere(
        (value) => value.wireName == type,
        orElse: () =>
            throw FormatException('Unknown service request type: $type'),
      ),
      status: StaffServiceRequestStatus.values.firstWhere(
        (value) => value.wireName == status,
        orElse: () =>
            throw FormatException('Unknown service request status: $status'),
      ),
      createdAt: _dateTime(json, 'createdAt'),
      note: json['note'] as String?,
      claimedByName: json['claimedByName'] as String?,
    );
  }

  static ManagedLocationLiveState _decodeManagedLocation(
    Map<String, Object?> json,
  ) {
    final type = _string(json, 'type');
    final availability = _string(json, 'serviceAvailability');
    final coordinates = json['coordinates'];
    return ManagedLocationLiveState(
      locationId: _string(json, 'id'),
      locationName: _string(json, 'name'),
      locationType: switch (type) {
        'restaurant' => ManagedLocationType.restaurant,
        'food_truck' => ManagedLocationType.foodTruck,
        _ => throw FormatException('Unknown location type: $type'),
      },
      availability: LocationServiceAvailability.values.firstWhere(
        (value) => value.wireName == availability,
        orElse: () => throw FormatException(
          'Unknown service availability: $availability',
        ),
      ),
      coordinates: coordinates is Map
          ? GeoCoordinates(
              latitude: _number(coordinates, 'latitude'),
              longitude: _number(coordinates, 'longitude'),
            )
          : null,
      locationUpdatedAt: _optionalDateTime(
        json['locationUpdatedAt'],
        'locationUpdatedAt',
      ),
      locationStale: json['locationStale'] == true,
    );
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

  static DateTime _dateTime(Map<String, Object?> json, String key) {
    final value = _optionalDateTime(json[key], key);
    if (value == null) throw FormatException('Invalid $key');
    return value;
  }

  static DateTime? _optionalDateTime(Object? value, String key) {
    if (value == null) return null;
    if (value is! String) throw FormatException('Invalid $key');
    final parsed = DateTime.tryParse(value)?.toUtc();
    if (parsed == null) throw FormatException('Invalid $key');
    return parsed;
  }

  static List<String> _stringList(Object? value) => value is List
      ? value.whereType<String>().toList(growable: false)
      : const [];
}
