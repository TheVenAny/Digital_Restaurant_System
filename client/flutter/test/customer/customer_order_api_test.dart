import 'dart:convert';

import 'package:digital_restaurant_system/customer/customer.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test(
    'submits delivery, schedule, and update preferences to the API',
    () async {
      final requests = <http.Request>[];
      final httpClient = MockClient((request) async {
        requests.add(request);
        if (request.url.path.endsWith('/notifications')) {
          return http.Response('', 204);
        }
        return http.Response(
          jsonEncode({
            'id': 'order-1',
            'status': 'pending_payment',
            'paymentStatus': 'requires_action',
            'trackingAccessToken': 'private-token',
            'paymentAction': {
              'redirectUrl': 'https://checkout.example.invalid/order-1',
            },
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });
      final restClient = RestClient(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
        httpClient: httpClient,
      );
      final api = CustomerApiClient(restClient: restClient);
      final scheduledAt = DateTime.utc(2026, 11, 20, 18, 30);

      final payment = await api.submitOrder(
        locationId: 'restaurant-1',
        fulfillmentMethod: 'delivery',
        items: const [
          {
            'menuItemId': 'meal-1',
            'quantity': 1,
            'unitPriceMinor': 1299,
            'optionIds': <String>[],
          },
        ],
        idempotencyKey: 'checkout-test-key',
        deliveryAddress: '100 Main Street',
        deliveryLatitude: 40.4237,
        deliveryLongitude: -86.9212,
        requestedFulfillmentAt: scheduledAt,
        notificationEmail: 'guest@example.test',
        notificationPhone: '+12025550123',
      );
      await api.updateOrderNotifications(
        orderId: payment.orderId,
        trackingAccessToken: payment.trackingAccessToken!,
        channels: {'text', 'email'},
      );

      final orderPayload =
          jsonDecode(requests.first.body) as Map<String, dynamic>;
      expect(orderPayload['deliveryAddress'], '100 Main Street');
      expect(orderPayload['deliveryLatitude'], 40.4237);
      expect(orderPayload['deliveryLongitude'], -86.9212);
      expect(orderPayload['notifications'], {
        'channels': ['email', 'text'],
        'email': 'guest@example.test',
        'phone': '+12025550123',
      });
      expect(
        orderPayload['requestedFulfillmentAt'],
        scheduledAt.toIso8601String(),
      );
      expect(requests.last.method, 'PUT');
      expect(requests.last.headers['x-order-access-token'], 'private-token');
      expect(jsonDecode(requests.last.body), {
        'channels': ['email', 'text'],
      });

      restClient.close();
    },
  );

  test(
    'checks the authoritative payment outcome without simulating it',
    () async {
      late http.Request captured;
      final httpClient = MockClient((request) async {
        captured = request;
        return http.Response(
          jsonEncode({
            'id': 'order-2',
            'status': 'accepted',
            'paymentStatus': 'paid',
            'paymentAction': null,
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final restClient = RestClient(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
        httpClient: httpClient,
      );
      final api = CustomerApiClient(restClient: restClient);

      final outcome = await api.fetchPaymentOutcome(
        orderId: 'order-2',
        trackingAccessToken: 'private-token',
      );

      expect(captured.method, 'GET');
      expect(captured.url.path, '/api/v1/orders/order-2');
      expect(captured.url.path, isNot(contains('simulate')));
      expect(captured.headers['x-order-access-token'], 'private-token');
      expect(outcome.state, HostedPaymentState.paid);

      restClient.close();
    },
  );
}
