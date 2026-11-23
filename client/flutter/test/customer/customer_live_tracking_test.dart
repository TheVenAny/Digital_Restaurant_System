import 'package:digital_restaurant_system/customer/customer.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';

void main() {
  test(
    'connects order events with the private short-lived credential',
    () async {
      Uri? connectedUri;
      final socket = RecoveringWebSocketClient(
        config: ApiConfig(
          baseUri: Uri.parse('https://restaurant.example.test/api/v1'),
        ),
        reloadFromRest: (_) async {},
        connector: (uri) {
          connectedUri = uri;
          throw StateError('stop after capturing the authenticated URI');
        },
      );
      final errors = <Object>[];
      final errorSubscription = socket.errors.listen(errors.add);
      final rest = RestClient(
        config: ApiConfig(
          baseUri: Uri.parse('https://restaurant.example.test/api/v1'),
        ),
        httpClient: MockClient(
          (_) async => throw StateError('REST not expected'),
        ),
      );
      final api = CustomerApiClient(restClient: rest, websocketClient: socket);

      final eventSubscription = api
          .watchOrder('order-1', trackingAccessToken: 'private-guest-token')
          .listen((_) {});
      await Future<void>.delayed(Duration.zero);

      expect(connectedUri?.scheme, 'wss');
      expect(connectedUri?.path, '/api/v1/events');
      expect(connectedUri?.queryParameters['token'], 'private-guest-token');
      expect(errors, isNotEmpty);

      await eventSubscription.cancel();
      await errorSubscription.cancel();
      await socket.dispose();
      rest.close();
    },
  );
}
