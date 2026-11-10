import 'dart:async';

import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test(
    'routes low-stock and menu events only for the selected location',
    () async {
      final client = _FakeLiveClient();
      final refreshed = <LocationDataRefreshTarget>[];
      final session = LocationDataLiveSession(
        client: client,
        onRefresh: (target) async => refreshed.add(target),
        onAccessRevoked: (_) {},
      );
      await session.start('location-a');

      client.addEvent(
        _event(
          id: '1',
          type: 'inventory.low_stock',
          resourceId: 'tomato',
          locationId: 'location-b',
        ),
      );
      client.addEvent(
        _event(
          id: '2',
          type: 'inventory.low_stock',
          resourceId: 'tomato',
          locationId: 'location-a',
        ),
      );
      client.addEvent(
        _event(
          id: '3',
          type: 'menu.availability_changed',
          resourceId: 'location-a',
        ),
      );
      await Future<void>.delayed(Duration.zero);

      expect(refreshed, [
        LocationDataRefreshTarget.inventory,
        LocationDataRefreshTarget.menu,
      ]);
      expect(client.resources.single.id, 'location-a');

      await session.dispose();
      await client.dispose();
    },
  );
}

ApiEvent _event({
  required String id,
  required String type,
  required String resourceId,
  String? locationId,
}) {
  return ApiEvent(
    eventId: id,
    eventType: type,
    occurredAt: DateTime.utc(2026, 11, 9),
    resource: ApiResource(
      kind: ApiResourceKind.locationOperations,
      id: resourceId,
      locationId: locationId,
    ),
    data: const {},
  );
}

final class _FakeLiveClient implements LiveEventClient {
  final _events = StreamController<ApiEvent>.broadcast(sync: true);
  final _errors = StreamController<Object>.broadcast(sync: true);
  final resources = <ApiResource>{};

  @override
  Stream<ApiEvent> get events => _events.stream;

  @override
  Stream<Object> get errors => _errors.stream;

  @override
  Future<void> connect() async {}

  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {
    resources.add(resource);
  }

  @override
  void unsubscribe(ApiResource resource) => resources.remove(resource);

  void addEvent(ApiEvent event) => _events.add(event);

  Future<void> dispose() async {
    await _events.close();
    await _errors.close();
  }
}
