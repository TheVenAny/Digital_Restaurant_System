import 'dart:async';

import 'api_models.dart';
import 'websocket_client.dart';

enum OperationalRefreshTarget {
  staffQueue,
  serviceRequests,
  locationOperations,
}

typedef OperationalRefresh =
    Future<void> Function(OperationalRefreshTarget target);
typedef OperationalAccessRevoked = void Function(ApiResource? resource);
typedef OperationalLiveError = void Function(Object error);

/// Routes authorized operational events to authoritative REST refreshes.
final class OperationalLiveSession {
  OperationalLiveSession({
    required LiveEventClient client,
    required OperationalRefresh onRefresh,
    required OperationalAccessRevoked onAccessRevoked,
    OperationalLiveError? onError,
  }) : _client = client,
       _onRefresh = onRefresh,
       _onAccessRevoked = onAccessRevoked,
       _onError = onError;

  final LiveEventClient _client;
  final OperationalRefresh _onRefresh;
  final OperationalAccessRevoked _onAccessRevoked;
  final OperationalLiveError? _onError;
  final Set<ApiResource> _resources = {};
  StreamSubscription<ApiEvent>? _eventSubscription;
  StreamSubscription<Object>? _errorSubscription;
  String? _locationId;

  Future<void> start(String locationId) async {
    if (_locationId == locationId) return;
    await stop();
    _locationId = locationId;
    _eventSubscription = _client.events.listen(_handleEvent);
    _errorSubscription = _client.errors.listen(_handleError);
    _resources.addAll({
      ApiResource(kind: ApiResourceKind.staffQueue, id: locationId),
      ApiResource(kind: ApiResourceKind.serviceRequests, id: locationId),
      ApiResource(kind: ApiResourceKind.locationOperations, id: locationId),
    });
    for (final resource in _resources) {
      _client.subscribe(resource);
    }
    await _client.connect();
  }

  Future<void> stop() async {
    for (final resource in _resources) {
      _client.unsubscribe(resource);
    }
    _resources.clear();
    _locationId = null;
    await _eventSubscription?.cancel();
    await _errorSubscription?.cancel();
    _eventSubscription = null;
    _errorSubscription = null;
  }

  Future<void> dispose() => stop();

  void _handleEvent(ApiEvent event) {
    if (event.resource.id != _locationId) return;
    final target = switch (event.eventType) {
      'order.created' ||
      'order.status_changed' ||
      'order.payment_changed' ||
      'order.availability_changed' => OperationalRefreshTarget.staffQueue,
      'service_request.created' ||
      'service_request.updated' => OperationalRefreshTarget.serviceRequests,
      'location.availability_changed' || 'location.position_changed' =>
        OperationalRefreshTarget.locationOperations,
      _ => null,
    };
    if (target != null) {
      unawaited(_refresh(target));
    }
  }

  Future<void> _refresh(OperationalRefreshTarget target) async {
    try {
      await _onRefresh(target);
    } on Object catch (error) {
      _onError?.call(error);
    }
  }

  void _handleError(Object error) {
    if (error is SubscriptionRejectedException && error.isAccessRevoked) {
      _onAccessRevoked(error.resource);
      return;
    }
    _onError?.call(error);
  }
}
