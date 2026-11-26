import 'dart:async';
import 'dart:collection';
import 'dart:convert';
import 'dart:math' as math;

import 'package:web_socket_channel/status.dart' as status;
import 'package:web_socket_channel/web_socket_channel.dart';

import 'api_config.dart';
import 'api_models.dart';

typedef WebSocketConnector = FutureOr<WebSocketChannel> Function(Uri uri);
typedef RestReload = Future<void> Function(Set<ApiResource> resources);

enum LiveConnectionState { disconnected, connecting, connected, reconnecting }

abstract interface class LiveEventClient {
  Stream<ApiEvent> get events;
  Stream<Object> get errors;
  Future<void> connect();
  void subscribe(ApiResource resource, {String? afterEventId});
  void unsubscribe(ApiResource resource);
}

final class SubscriptionRejectedException implements Exception {
  const SubscriptionRejectedException({
    required this.code,
    required this.message,
    this.resource,
  });

  final String code;
  final String message;
  final ApiResource? resource;

  bool get isAccessRevoked => const {
    'access_revoked',
    'forbidden',
    'grant_revoked',
    'unauthorized',
  }.contains(code);

  @override
  String toString() => 'SubscriptionRejectedException($code): $message';
}

/// WebSocket client that treats REST as authoritative after every reconnect.
final class RecoveringWebSocketClient implements LiveEventClient {
  RecoveringWebSocketClient({
    required ApiConfig config,
    required RestReload reloadFromRest,
    WebSocketConnector? connector,
  }) : _config = config,
       _reloadFromRest = reloadFromRest,
       _connector = connector ?? WebSocketChannel.connect;

  static const _deduplicationWindow = 512;

  final ApiConfig _config;
  final RestReload _reloadFromRest;
  final WebSocketConnector _connector;
  String? _accessToken;
  Future<String> Function()? _accessTokenProvider;
  final Map<ApiResource, String?> _resources = {};
  final Map<ApiResource, String> _serverSubscriptionIds = {};
  final Map<String, ApiResource> _pendingSubscriptionRequests = {};
  final Set<String> _recentEventIds = {};
  final ListQueue<String> _eventIdOrder = ListQueue();
  final StreamController<ApiEvent> _eventController =
      StreamController.broadcast(sync: true);
  final StreamController<LiveConnectionState> _stateController =
      StreamController.broadcast(sync: true);
  final StreamController<Object> _errorController = StreamController.broadcast(
    sync: true,
  );

  WebSocketChannel? _channel;
  StreamSubscription<Object?>? _socketSubscription;
  Timer? _reconnectTimer;
  LiveConnectionState _state = LiveConnectionState.disconnected;
  int _generation = 0;
  int _reconnectAttempts = 0;
  int _requestSequence = 0;
  bool _manuallyDisconnected = true;
  bool _hasConnected = false;
  bool _disposed = false;

  @override
  Stream<ApiEvent> get events => _eventController.stream;
  Stream<LiveConnectionState> get states => _stateController.stream;
  @override
  Stream<Object> get errors => _errorController.stream;
  LiveConnectionState get state => _state;
  Set<ApiResource> get subscribedResources => Set.unmodifiable(_resources.keys);

  /// Configures the short-lived credential used for the next connection.
  ///
  /// Browsers cannot set an Authorization header during a WebSocket upgrade,
  /// so the API accepts the short-lived token on the secure connection URI.
  void setAccessToken(String accessToken) {
    _ensureUsable();
    final normalized = accessToken.trim();
    if (normalized.isEmpty) {
      throw ArgumentError.value(
        accessToken,
        'accessToken',
        'must not be empty',
      );
    }
    if (_state != LiveConnectionState.disconnected &&
        _accessToken != normalized) {
      throw StateError('Cannot replace WebSocket credentials while connected');
    }
    _accessToken = normalized;
    _accessTokenProvider = null;
  }

  /// Requests a fresh credential before each connection or reconnect.
  void setAccessTokenProvider(Future<String> Function() provider) {
    _ensureUsable();
    _accessTokenProvider = provider;
    _accessToken = null;
  }

  @override
  Future<void> connect() async {
    _ensureUsable();
    if (_state == LiveConnectionState.connected ||
        _state == LiveConnectionState.connecting) {
      return;
    }
    _manuallyDisconnected = false;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;
    await _open(isReconnect: _hasConnected);
  }

  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {
    _ensureUsable();
    _resources[resource] = afterEventId ?? _resources[resource];
    if (_state == LiveConnectionState.connected) {
      _sendSubscribe(resource);
    }
  }

  @override
  void unsubscribe(ApiResource resource) {
    _ensureUsable();
    _resources.remove(resource);
    final subscriptionId = _serverSubscriptionIds.remove(resource);
    if (_state != LiveConnectionState.connected || subscriptionId == null) {
      return;
    }
    _send({
      'type': 'unsubscribe',
      'requestId': _nextRequestId(),
      'subscriptionId': subscriptionId,
    });
  }

  Future<void> disconnect() async {
    if (_disposed) {
      return;
    }
    _manuallyDisconnected = true;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;
    _generation++;
    final subscription = _socketSubscription;
    final channel = _channel;
    _socketSubscription = null;
    _channel = null;
    await subscription?.cancel();
    await channel?.sink.close(status.normalClosure);
    _setState(LiveConnectionState.disconnected);
  }

  Future<void> dispose() async {
    if (_disposed) {
      return;
    }
    await disconnect();
    _disposed = true;
    await Future.wait([
      _eventController.close(),
      _stateController.close(),
      _errorController.close(),
    ]);
  }

  Future<void> _open({required bool isReconnect}) async {
    final generation = ++_generation;
    _setState(
      isReconnect
          ? LiveConnectionState.reconnecting
          : LiveConnectionState.connecting,
    );

    WebSocketChannel? channel;
    try {
      final provider = _accessTokenProvider;
      final token = provider == null ? _accessToken : await provider();
      if (generation != _generation || _manuallyDisconnected) {
        return;
      }
      final endpoint = token == null
          ? _config.eventsUri
          : _config.eventsUri.replace(
              queryParameters: {
                ..._config.eventsUri.queryParameters,
                'token': token,
              },
            );
      channel = await _connector(endpoint);
      if (generation != _generation || _manuallyDisconnected) {
        await channel.sink.close(status.normalClosure);
        return;
      }
      _channel = channel;
      _socketSubscription = channel.stream.listen(
        (message) => _onMessage(message),
        onError: (Object error, StackTrace stackTrace) {
          _errorController.add(error);
          unawaited(_onSocketClosed(generation));
        },
        onDone: () => unawaited(_onSocketClosed(generation)),
        cancelOnError: false,
      );
      await channel.ready;

      if (generation != _generation || _manuallyDisconnected) {
        return;
      }
      if (isReconnect && _resources.isNotEmpty) {
        await _reloadFromRest(Set.unmodifiable(_resources.keys));
      }
      if (generation != _generation || _manuallyDisconnected) {
        return;
      }

      _serverSubscriptionIds.clear();
      _pendingSubscriptionRequests.clear();
      _reconnectAttempts = 0;
      _hasConnected = true;
      _setState(LiveConnectionState.connected);
      for (final resource in _resources.keys) {
        _sendSubscribe(resource);
      }
    } on Object catch (error) {
      if (generation == _generation && !_manuallyDisconnected) {
        _errorController.add(error);
        await _discardChannel();
        _scheduleReconnect();
      }
      rethrow;
    }
  }

  Future<void> _onSocketClosed(int generation) async {
    if (generation != _generation || _manuallyDisconnected || _disposed) {
      return;
    }
    _generation++;
    await _discardChannel();
    _scheduleReconnect();
  }

  Future<void> _discardChannel() async {
    final subscription = _socketSubscription;
    final channel = _channel;
    _socketSubscription = null;
    _channel = null;
    await subscription?.cancel();
    await channel?.sink.close(status.normalClosure);
  }

  void _scheduleReconnect() {
    if (_manuallyDisconnected || _disposed || _reconnectTimer != null) {
      return;
    }
    _setState(LiveConnectionState.reconnecting);
    final multiplier = 1 << math.min(_reconnectAttempts, 10);
    final delayMilliseconds = math.min(
      _config.reconnectMaxDelay.inMilliseconds,
      _config.reconnectInitialDelay.inMilliseconds * multiplier,
    );
    _reconnectAttempts++;
    _reconnectTimer = Timer(Duration(milliseconds: delayMilliseconds), () {
      _reconnectTimer = null;
      unawaited(_open(isReconnect: true).catchError((Object _) {}));
    });
  }

  void _onMessage(Object? rawMessage) {
    try {
      final Object? decoded;
      if (rawMessage is String) {
        decoded = jsonDecode(rawMessage);
      } else if (rawMessage is List<int>) {
        decoded = jsonDecode(utf8.decode(rawMessage));
      } else {
        throw const FormatException('Unsupported WebSocket message type');
      }
      if (decoded is! Map) {
        throw const FormatException('WebSocket message must be an object');
      }
      final message = Map<String, Object?>.from(decoded);

      if (_handleSubscriptionAcknowledgement(message) ||
          _handleReplayUnavailable(message) ||
          _handleSubscriptionRejection(message)) {
        return;
      }

      final event = ApiEvent.fromJson(message);
      if (!_recentEventIds.add(event.eventId)) {
        return;
      }
      _eventIdOrder.addLast(event.eventId);
      if (_eventIdOrder.length > _deduplicationWindow) {
        _recentEventIds.remove(_eventIdOrder.removeFirst());
      }
      for (final resource in _resources.keys.toList(growable: false)) {
        final matches =
            resource == event.resource ||
            (resource.kind == ApiResourceKind.serviceRequests &&
                event.eventType.startsWith('service_request.') &&
                event.resource.locationId ==
                    (resource.locationId ?? resource.id));
        if (matches) {
          _resources[resource] = event.eventId;
        }
      }
      _eventController.add(event);
    } on Object catch (error) {
      _errorController.add(error);
    }
  }

  bool _handleSubscriptionAcknowledgement(JsonObject message) {
    if (message['type'] != 'subscribed') {
      return false;
    }
    final requestId = message['requestId'];
    final subscriptionId = message['subscriptionId'];
    if (requestId is String && subscriptionId is String) {
      final resource = _pendingSubscriptionRequests.remove(requestId);
      if (resource != null) {
        _serverSubscriptionIds[resource] = subscriptionId;
      }
    }
    return true;
  }

  bool _handleReplayUnavailable(JsonObject message) {
    if ((message['type'] != 'subscription_error' &&
            message['type'] != 'error') ||
        message['code'] != 'replay_unavailable') {
      return false;
    }
    final resourceValue = message['resource'];
    final requestId = message['requestId'];
    final resource = resourceValue is Map
        ? ApiResource.fromJson(Map<String, Object?>.from(resourceValue))
        : requestId is String
        ? _pendingSubscriptionRequests.remove(requestId)
        : null;
    if (resource == null) return true;
    if (!_resources.containsKey(resource)) {
      return true;
    }
    _resources[resource] = null;
    unawaited(_reloadAfterReplayFailure(resource));
    return true;
  }

  bool _handleSubscriptionRejection(JsonObject message) {
    final isSubscriptionError =
        message['type'] == 'subscription_error' ||
        (message['type'] == 'error' && message['code'] == 'subscription_error');
    if (!isSubscriptionError) {
      return false;
    }
    final requestId = message['requestId'];
    ApiResource? resource;
    final resourceValue = message['resource'];
    if (resourceValue is Map) {
      resource = ApiResource.fromJson(Map<String, Object?>.from(resourceValue));
    } else if (requestId is String) {
      resource = _pendingSubscriptionRequests[requestId];
    }
    if (requestId is String) {
      _pendingSubscriptionRequests.remove(requestId);
    }
    if (resource != null) {
      _resources.remove(resource);
      _serverSubscriptionIds.remove(resource);
      _pendingSubscriptionRequests.removeWhere(
        (_, pendingResource) => pendingResource == resource,
      );
    }
    final code = message['code'] is String
        ? message['code']! as String
        : 'subscription_rejected';
    final detail = message['message'] is String
        ? message['message']! as String
        : 'Live subscription was rejected';
    _errorController.add(
      SubscriptionRejectedException(
        code: code,
        message: detail,
        resource: resource,
      ),
    );
    return true;
  }

  Future<void> _reloadAfterReplayFailure(ApiResource resource) async {
    try {
      await _reloadFromRest({resource});
      if (_state == LiveConnectionState.connected &&
          _resources.containsKey(resource)) {
        _sendSubscribe(resource);
      }
    } on Object catch (error) {
      _errorController.add(error);
      await _onSocketClosed(_generation);
    }
  }

  void _sendSubscribe(ApiResource resource) {
    final requestId = _nextRequestId();
    _pendingSubscriptionRequests[requestId] = resource;
    _send({
      'type': 'subscribe',
      'requestId': requestId,
      'resource': resource.toJson(),
      if (_resources[resource] case final String eventId)
        'afterEventId': eventId,
    });
  }

  void _send(JsonObject message) {
    final channel = _channel;
    if (channel == null || _state != LiveConnectionState.connected) {
      return;
    }
    channel.sink.add(jsonEncode(message));
  }

  String _nextRequestId() {
    _requestSequence++;
    return '${DateTime.now().microsecondsSinceEpoch}-$_requestSequence';
  }

  void _setState(LiveConnectionState nextState) {
    if (_state == nextState) {
      return;
    }
    _state = nextState;
    _stateController.add(nextState);
  }

  void _ensureUsable() {
    if (_disposed) {
      throw StateError('RecoveringWebSocketClient has been disposed');
    }
  }
}
