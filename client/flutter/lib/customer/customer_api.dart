import 'dart:async';

import '../shared/data/api_models.dart';
import '../shared/data/rest_client.dart';
import '../shared/data/websocket_client.dart';
import 'checkout/checkout_models.dart';
import 'locations/location_models.dart';
import 'menu/menu_models.dart';
import 'orders/order_models.dart';

final class CustomerApiClient {
  CustomerApiClient({
    required RestClient restClient,
    RecoveringWebSocketClient? websocketClient,
  }) : _restClient = restClient,
       _websocketClient = websocketClient;

  final RestClient _restClient;
  final RecoveringWebSocketClient? _websocketClient;

  Future<List<RestaurantLocation>> loadLocations() async {
    final response = await _restClient.get(
      '/locations',
      decode: (payload) => _decodeList(payload)
          .map((item) {
            return RestaurantLocation.fromJson(
              Map<String, Object?>.from(item as Map),
            );
          })
          .toList(growable: false),
    );
    return response.data;
  }

  Future<List<CustomerMenuItem>> loadMenu(String locationId) async {
    final response = await _restClient.get(
      '/locations/$locationId/menu',
      decode: (payload) => _decodeList(payload)
          .map((item) {
            return CustomerMenuItem.fromJson(
              Map<String, Object?>.from(item as Map),
            );
          })
          .toList(growable: false),
    );
    return response.data;
  }

  Future<HostedPaymentViewData> submitOrder({
    required String locationId,
    required String fulfillmentMethod,
    required List<Map<String, Object?>> items,
    String? idempotencyKey,
    String? deliveryAddress,
    double? deliveryLatitude,
    double? deliveryLongitude,
    DateTime? requestedFulfillmentAt,
    String? notificationEmail,
    String? notificationPhone,
  }) async {
    final key =
        idempotencyKey ?? DateTime.now().microsecondsSinceEpoch.toString();
    final payload = <String, Object?>{
      'locationId': locationId,
      'fulfillmentMethod': fulfillmentMethod,
      'items': items,
      if (notificationEmail != null || notificationPhone != null)
        'notifications': {
          'channels': [
            if (notificationEmail != null) 'email',
            if (notificationPhone != null) 'text',
          ],
          'email': ?notificationEmail,
          'phone': ?notificationPhone,
        },
      if (requestedFulfillmentAt != null)
        'requestedFulfillmentAt': requestedFulfillmentAt
            .toUtc()
            .toIso8601String(),
    };
    if (deliveryAddress != null) {
      payload['deliveryAddress'] = deliveryAddress;
    }
    if (deliveryLatitude != null && deliveryLongitude != null) {
      payload['deliveryLatitude'] = deliveryLatitude;
      payload['deliveryLongitude'] = deliveryLongitude;
    }

    final response = await _restClient.post(
      '/orders',
      body: payload,
      headers: {'Idempotency-Key': key},
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return _hostedPaymentForOrder(response.data);
  }

  /// Saves optional order-update channels while keeping web tracking active.
  Future<void> updateOrderNotifications({
    required String orderId,
    required String trackingAccessToken,
    required Set<String> channels,
    String? email,
    String? phone,
  }) async {
    await _restClient.put<void>(
      '/orders/$orderId/notifications',
      body: {
        'channels': channels.toList(growable: false)..sort(),
        'email': ?email,
        'phone': ?phone,
      },
      headers: {'X-Order-Access-Token': trackingAccessToken},
      decode: (_) {},
    );
  }

  Future<OrderTrackingViewData> fetchOrder({
    required String orderId,
    String? trackingAccessToken,
  }) async {
    final headers = <String, String>{};
    if (trackingAccessToken != null && trackingAccessToken.isNotEmpty) {
      headers['X-Order-Access-Token'] = trackingAccessToken;
    }
    final response = await _restClient.get(
      '/orders/$orderId',
      headers: headers,
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return OrderTrackingViewData.fromJson(response.data);
  }

  /// Re-reads the server-authoritative payment outcome after hosted checkout.
  ///
  /// The client never declares a payment successful based on the browser
  /// redirect alone; a verified provider webhook must update this resource.
  Future<HostedPaymentViewData> fetchPaymentOutcome({
    required String orderId,
    String? trackingAccessToken,
  }) async {
    final headers = <String, String>{};
    if (trackingAccessToken != null && trackingAccessToken.isNotEmpty) {
      headers['X-Order-Access-Token'] = trackingAccessToken;
    }
    final response = await _restClient.get(
      '/orders/$orderId',
      headers: headers,
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return _hostedPaymentForOrder(response.data);
  }

  Future<PrivateOrderAccess?> requestPrivateOrderAccess({
    required String orderId,
    required String trackingAccessToken,
  }) async {
    if (orderId.isEmpty || trackingAccessToken.isEmpty) {
      return null;
    }
    return PrivateOrderAccess(
      orderId: orderId,
      trackingAccessToken: trackingAccessToken,
    );
  }

  Future<HostedPaymentViewData> completeTestPayment(
    PrivateOrderAccess access,
  ) async {
    final response = await _restClient.post(
      '/orders/${Uri.encodeComponent(access.orderId)}/payment/simulate',
      headers: {'X-Order-Access-Token': access.trackingAccessToken},
      body: const {'outcome': 'paid'},
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return _hostedPaymentForOrder(response.data);
  }

  Stream<ApiEvent> watchOrder(String orderId, {String? trackingAccessToken}) {
    final websocket = _websocketClient;
    if (websocket == null) {
      return const Stream.empty();
    }
    final resource = ApiResource(kind: ApiResourceKind.order, id: orderId);
    if (trackingAccessToken != null && trackingAccessToken.isNotEmpty) {
      websocket.setAccessTokenProvider(() async {
        final response = await _restClient.post<String>(
          '/orders/${Uri.encodeComponent(orderId)}/tracking/events-token',
          headers: {'X-Order-Access-Token': trackingAccessToken},
          decode: (value) {
            final token = value is Map ? value['accessToken'] : null;
            if (token is! String || token.isEmpty) {
              throw const FormatException('Missing live order access token');
            }
            return token;
          },
        );
        return response.data;
      });
    }
    websocket.subscribe(resource);
    unawaited(websocket.connect().catchError((Object _) {}));
    return websocket.events.where(
      (event) =>
          event.resource.kind == ApiResourceKind.order &&
          event.resource.id == orderId,
    );
  }

  Stream<LiveConnectionState> get liveConnectionStates =>
      _websocketClient?.states ??
      Stream<LiveConnectionState>.value(LiveConnectionState.disconnected);

  Stream<Object> get liveErrors =>
      _websocketClient?.errors ?? const Stream<Object>.empty();

  void stopWatchingOrder(String orderId) {
    final websocket = _websocketClient;
    if (websocket == null) return;
    websocket.unsubscribe(
      ApiResource(kind: ApiResourceKind.order, id: orderId),
    );
    if (websocket.subscribedResources.isEmpty) {
      unawaited(websocket.disconnect());
    }
  }

  HostedPaymentViewData _hostedPaymentForOrder(Map<String, Object?> payload) {
    final orderId = payload['id'];
    final paymentStatus = payload['paymentStatus'];
    final paymentAction = payload['paymentAction'];
    final trackingAccessToken = payload['trackingAccessToken'];
    final redirect = paymentAction is Map ? paymentAction['redirectUrl'] : null;
    final state = _paymentStateFor(payload, paymentStatus, redirect);
    return HostedPaymentViewData(
      orderId: orderId is String ? orderId : 'unknown-order',
      state: state,
      redirectUri: redirect is String ? Uri.tryParse(redirect) : null,
      localTestCheckout:
          paymentAction is Map &&
          paymentAction['type'] == 'local_test_checkout',
      detail: payload['message'] as String?,
      trackingAccessToken: trackingAccessToken is String
          ? trackingAccessToken
          : null,
    );
  }

  HostedPaymentState _paymentStateFor(
    Map<String, Object?> payload,
    Object? paymentStatus,
    Object? redirect,
  ) {
    final raw = paymentStatus is String ? paymentStatus : null;
    if (raw == 'paid') {
      return HostedPaymentState.paid;
    }
    if (raw == 'failed') {
      return HostedPaymentState.failed;
    }
    if (raw == 'refunded') {
      return HostedPaymentState.cancelled;
    }
    if (payload['status'] == 'pending_payment' || redirect is String) {
      return HostedPaymentState.requiresAction;
    }
    return HostedPaymentState.unknown;
  }

  List<Object?> _decodeList(Object? payload) {
    if (payload is! List) {
      return const <Object?>[];
    }
    return payload;
  }
}
