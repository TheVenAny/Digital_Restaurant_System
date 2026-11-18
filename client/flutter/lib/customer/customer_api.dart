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
    DateTime? requestedFulfillmentAt,
  }) async {
    final key =
        idempotencyKey ?? DateTime.now().microsecondsSinceEpoch.toString();
    final payload = <String, Object?>{
      'locationId': locationId,
      'fulfillmentMethod': fulfillmentMethod,
      'items': items,
      if (requestedFulfillmentAt != null)
        'requestedFulfillmentAt': requestedFulfillmentAt
            .toUtc()
            .toIso8601String(),
    };
    if (deliveryAddress != null) {
      payload['deliveryAddress'] = deliveryAddress;
    }

    final response = await _restClient.post(
      '/orders',
      body: payload,
      headers: {'Idempotency-Key': key},
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return _hostedPaymentForOrder(response.data);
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

  /// Completes the hosted payment through the backend's simulated gateway.
  ///
  /// Returns the updated order so the caller can confirm payment succeeded.
  Future<OrderTrackingViewData> completeSimulatedPayment({
    required String orderId,
    String? trackingAccessToken,
  }) async {
    final headers = <String, String>{};
    if (trackingAccessToken != null && trackingAccessToken.isNotEmpty) {
      headers['X-Order-Access-Token'] = trackingAccessToken;
    }
    final response = await _restClient.post(
      '/orders/$orderId/payment/simulate',
      body: const {'outcome': 'paid'},
      headers: headers,
      decode: (value) => Map<String, Object?>.from(value as Map),
    );
    return OrderTrackingViewData.fromJson(response.data);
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

  Stream<ApiEvent> watchOrder(String orderId, {String? trackingAccessToken}) {
    final websocket = _websocketClient;
    if (websocket == null) {
      return const Stream.empty();
    }
    final resource = ApiResource(kind: ApiResourceKind.order, id: orderId);
    websocket.subscribe(resource);
    return websocket.events.where((event) => event.resource == resource);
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
      detail: payload['message'] as String?,
      trackingAccessToken:
          trackingAccessToken is String ? trackingAccessToken : null,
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
