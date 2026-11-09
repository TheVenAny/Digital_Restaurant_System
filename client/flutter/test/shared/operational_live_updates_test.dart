import 'dart:async';

import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test(
    'routes live events to REST refresh and reports revoked access',
    () async {
      final client = _FakeLiveClient();
      final refreshed = <OperationalRefreshTarget>[];
      ApiResource? revoked;
      final session = OperationalLiveSession(
        client: client,
        onRefresh: (target) async => refreshed.add(target),
        onAccessRevoked: (resource) => revoked = resource,
      );

      await session.start('restaurant-1');
      expect(client.connected, isTrue);
      expect(client.resources, hasLength(3));

      client.addEvent(
        ApiEvent(
          eventId: 'event-1',
          eventType: 'order.status_changed',
          occurredAt: DateTime.utc(2026, 11, 9),
          resource: const ApiResource(
            kind: ApiResourceKind.staffQueue,
            id: 'restaurant-1',
          ),
          data: const {'status': 'preparing'},
        ),
      );
      await Future<void>.delayed(Duration.zero);
      expect(refreshed, [OperationalRefreshTarget.staffQueue]);

      const resource = ApiResource(
        kind: ApiResourceKind.staffQueue,
        id: 'restaurant-1',
      );
      client.addError(
        const SubscriptionRejectedException(
          code: 'access_revoked',
          message: 'Location grant revoked',
          resource: resource,
        ),
      );
      await Future<void>.delayed(Duration.zero);
      expect(revoked, resource);

      await session.dispose();
      await client.dispose();
    },
  );
}

final class _FakeLiveClient implements LiveEventClient {
  final _events = StreamController<ApiEvent>.broadcast(sync: true);
  final _errors = StreamController<Object>.broadcast(sync: true);
  final resources = <ApiResource>{};
  bool connected = false;

  @override
  Stream<ApiEvent> get events => _events.stream;

  @override
  Stream<Object> get errors => _errors.stream;

  @override
  Future<void> connect() async => connected = true;

  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {
    resources.add(resource);
  }

  @override
  void unsubscribe(ApiResource resource) {
    resources.remove(resource);
  }

  void addEvent(ApiEvent event) => _events.add(event);
  void addError(Object error) => _errors.add(error);

  Future<void> dispose() async {
    await _events.close();
    await _errors.close();
  }
}
