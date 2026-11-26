import 'dart:convert';

import 'package:digital_restaurant_system/customer/customer.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test(
    'connects order events with the private short-lived credential',
    () async {
      const guestToken = 'private-guest-token';
      const eventsToken = 'short-lived-events-token';
      final connectionFailure = StateError('stop after capturing the URI');
      Uri? connectedUri;
      final socket = RecoveringWebSocketClient(
        config: ApiConfig(
          baseUri: Uri.parse('https://restaurant.example.test/api/v1'),
        ),
        reloadFromRest: (_) async {},
        connector: (uri) {
          connectedUri = uri;
          throw connectionFailure;
        },
      );
      addTearDown(socket.dispose);
      final connectionError = socket.errors.first;
      final rest = RestClient(
        config: ApiConfig(
          baseUri: Uri.parse('https://restaurant.example.test/api/v1'),
        ),
        httpClient: MockClient((request) async {
          expect(request.method, 'POST');
          expect(
            request.url.path,
            '/api/v1/orders/order-1/tracking/events-token',
          );
          expect(request.headers['x-order-access-token'], guestToken);
          return http.Response(
            jsonEncode({'accessToken': eventsToken}),
            200,
            headers: {'content-type': 'application/json'},
          );
        }),
      );
      addTearDown(rest.close);
      final api = CustomerApiClient(restClient: rest, websocketClient: socket);

      final eventSubscription = api
          .watchOrder('order-1', trackingAccessToken: guestToken)
          .listen((_) {});
      addTearDown(eventSubscription.cancel);

      expect(await connectionError, same(connectionFailure));
      expect(connectedUri?.scheme, 'wss');
      expect(connectedUri?.path, '/api/v1/events');
      expect(connectedUri?.queryParameters['token'], eventsToken);
    },
  );
}
