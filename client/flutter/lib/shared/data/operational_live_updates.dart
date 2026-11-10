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

enum LocationDataRefreshTarget { inventory, menu }

typedef LocationDataRefresh =
    Future<void> Function(LocationDataRefreshTarget target);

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
    final eventLocationId = event.resource.locationId ?? event.resource.id;
    if (eventLocationId != _locationId) return;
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

/// Routes inventory and menu notifications only for the selected location.
final class LocationDataLiveSession {
  LocationDataLiveSession({
    required LiveEventClient client,
    required LocationDataRefresh onRefresh,
    required OperationalAccessRevoked onAccessRevoked,
    OperationalLiveError? onError,
  }) : _client = client,
       _onRefresh = onRefresh,
       _onAccessRevoked = onAccessRevoked,
       _onError = onError;

  final LiveEventClient _client;
  final LocationDataRefresh _onRefresh;
  final OperationalAccessRevoked _onAccessRevoked;
  final OperationalLiveError? _onError;
  StreamSubscription<ApiEvent>? _eventSubscription;
  StreamSubscription<Object>? _errorSubscription;
  ApiResource? _resource;
  String? _locationId;

  Future<void> start(String locationId) async {
    if (_locationId == locationId) return;
    await stop();
    _locationId = locationId;
    _resource = ApiResource(
      kind: ApiResourceKind.locationOperations,
      id: locationId,
    );
    _eventSubscription = _client.events.listen(_handleEvent);
    _errorSubscription = _client.errors.listen(_handleError);
    _client.subscribe(_resource!);
    await _client.connect();
  }

  Future<void> stop() async {
    final resource = _resource;
    if (resource != null) _client.unsubscribe(resource);
    _resource = null;
    _locationId = null;
    await _eventSubscription?.cancel();
    await _errorSubscription?.cancel();
    _eventSubscription = null;
    _errorSubscription = null;
  }

  Future<void> dispose() => stop();

  void _handleEvent(ApiEvent event) {
    final eventLocationId = event.resource.locationId ?? event.resource.id;
    if (eventLocationId != _locationId) return;
    final target = switch (event.eventType) {
      'inventory.low_stock' => LocationDataRefreshTarget.inventory,
      'menu.changed' ||
      'menu.availability_changed' => LocationDataRefreshTarget.menu,
      _ => null,
    };
    if (target != null) unawaited(_refresh(target));
  }

  Future<void> _refresh(LocationDataRefreshTarget target) async {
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
