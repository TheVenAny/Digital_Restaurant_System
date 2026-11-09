import 'dart:async';

import 'package:digital_restaurant_system/manager/manager.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('saves manager commands and refreshes live location state', () async {
    final gateway = _ManagerGateway();
    final live = _LiveClient();
    final controller = ManagerOperationsController(
      gateway: gateway,
      liveClient: live,
      initialOperations: _operations(LocationServiceAvailability.open),
      initialTruckPosition: TruckPositionSnapshot(
        locationId: 'truck-1',
        locationName: 'Truck One',
        coordinates: const GeoCoordinates(latitude: 40.4, longitude: -86.9),
        availability: LocationServiceAvailability.open,
        lastUpdatedAt: DateTime.utc(2026, 11, 9, 15),
      ),
      now: () => DateTime.utc(2026, 11, 9, 16),
    );

    await controller.initialize();
    expect(
      controller.operations?.availability,
      LocationServiceAvailability.paused,
    );
    expect(controller.truckPosition?.coordinates.latitude, 40.5);

    final draft = LocationOperationsDraft(
      availability: LocationServiceAvailability.open,
      serviceModes: const {LocationServiceMode.pickup},
      hours: const [
        DailyOperatingHours(
          day: 'Monday',
          opensAt: LocalTime(9, 0),
          closesAt: LocalTime(17, 0),
        ),
      ],
      maxConcurrentOrders: 25,
    );
    await controller.saveOperations(draft);
    expect(gateway.savedOperations, same(draft));
    expect(controller.operations?.maxConcurrentOrders, 25);

    gateway.liveAvailability = LocationServiceAvailability.closed;
    live.addEvent(
      ApiEvent(
        eventId: 'event-2',
        eventType: 'location.availability_changed',
        occurredAt: DateTime.utc(2026, 11, 9, 16),
        resource: const ApiResource(
          kind: ApiResourceKind.locationOperations,
          id: 'truck-1',
        ),
        data: const {'serviceAvailability': 'closed'},
      ),
    );
    await Future<void>.delayed(Duration.zero);
    await Future<void>.delayed(Duration.zero);
    expect(
      controller.operations?.availability,
      LocationServiceAvailability.closed,
    );

    controller.dispose();
    await live.dispose();
  });
}

LocationOperationsSnapshot _operations(
  LocationServiceAvailability availability,
) => LocationOperationsSnapshot(
  locationId: 'truck-1',
  locationName: 'Truck One',
  locationType: ManagedLocationType.foodTruck,
  availability: availability,
  serviceModes: const {LocationServiceMode.pickup},
  hours: const [
    DailyOperatingHours(
      day: 'Monday',
      opensAt: LocalTime(9, 0),
      closesAt: LocalTime(17, 0),
    ),
  ],
  maxConcurrentOrders: 20,
);

final class _ManagerGateway implements ManagerOperationsGateway {
  LocationServiceAvailability liveAvailability =
      LocationServiceAvailability.paused;
  LocationOperationsDraft? savedOperations;

  @override
  Future<ManagedLocationLiveState> getManagedLocation(String locationId) async {
    return ManagedLocationLiveState(
      locationId: 'truck-1',
      locationName: 'Truck One',
      locationType: ManagedLocationType.foodTruck,
      availability: liveAvailability,
      coordinates: const GeoCoordinates(latitude: 40.5, longitude: -86.8),
      locationUpdatedAt: DateTime.utc(2026, 11, 9, 15, 55),
    );
  }

  @override
  Future<void> updateLocationOperations(
    String locationId,
    LocationOperationsDraft draft,
  ) async {
    savedOperations = draft;
  }

  @override
  Future<void> updateTruckPosition(
    String locationId,
    TruckPositionDraft draft,
  ) async {}
}

final class _LiveClient implements LiveEventClient {
  final _events = StreamController<ApiEvent>.broadcast(sync: true);
  final _errors = StreamController<Object>.broadcast(sync: true);

  @override
  Stream<ApiEvent> get events => _events.stream;
  @override
  Stream<Object> get errors => _errors.stream;
  @override
  Future<void> connect() async {}
  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {}
  @override
  void unsubscribe(ApiResource resource) {}

  void addEvent(ApiEvent event) => _events.add(event);

  Future<void> dispose() async {
    await _events.close();
    await _errors.close();
  }
}
