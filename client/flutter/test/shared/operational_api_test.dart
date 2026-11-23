import 'dart:convert';

import 'package:digital_restaurant_system/manager/operations/operations.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:digital_restaurant_system/staff/orders/orders.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('loads an authorized location-scoped staff queue', () async {
    late http.Request captured;
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
      accessTokenProvider: () async => 'staff-token',
      httpClient: MockClient((request) async {
        captured = request;
        return http.Response(
          jsonEncode([
            {
              'id': 'order-1',
              'locationId': 'restaurant-1',
              'fulfillmentMethod': 'pickup',
              'status': 'accepted',
              'items': [
                {'menuItemId': 'pizza-1', 'name': 'Pizza', 'quantity': 1},
              ],
              'total': {'amountMinor': 1299, 'currency': 'USD'},
              'updatedAt': '2026-11-09T15:00:00Z',
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
    );

    final orders = await OperationalApi(client).getStaffQueue('restaurant-1');

    expect(captured.url.path, '/api/v1/staff/queue');
    expect(captured.url.queryParameters['locationId'], 'restaurant-1');
    expect(captured.headers['Authorization'], 'Bearer staff-token');
    expect(orders.single.status, StaffOrderStatus.accepted);
    expect(orders.single.lines.single.name, 'Pizza');
  });

  test('maps a forbidden response to an operational access denial', () async {
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
      httpClient: MockClient(
        (_) async => http.Response(
          jsonEncode({'detail': 'Location grant was revoked'}),
          403,
          headers: {'content-type': 'application/json'},
        ),
      ),
    );

    await expectLater(
      OperationalApi(client).getServiceRequests('truck-1'),
      throwsA(
        isA<OperationalAccessDeniedException>().having(
          (error) => error.message,
          'message',
          'Location grant was revoked',
        ),
      ),
    );
  });

  test(
    'sends manager operation and truck position contract payloads',
    () async {
      final requests = <http.Request>[];
      final client = RestClient(
        config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
        httpClient: MockClient((request) async {
          requests.add(request);
          return http.Response('', 200);
        }),
      );
      final api = OperationalApi(client);
      final operations = LocationOperationsDraft(
        availability: LocationServiceAvailability.open,
        serviceModes: const {LocationServiceMode.pickup},
        hours: const [
          DailyOperatingHours(
            day: 'Monday',
            opensAt: LocalTime(9, 0),
            closesAt: LocalTime(17, 0),
          ),
        ],
        maxConcurrentOrders: 20,
      );

      await api.updateLocationOperations('truck-1', operations);
      await api.updateTruckPosition(
        'truck-1',
        const TruckPositionDraft(
          coordinates: GeoCoordinates(latitude: 40.42, longitude: -86.91),
          availability: LocationServiceAvailability.paused,
        ),
      );

      expect(requests[0].method, 'PATCH');
      expect(
        requests[0].url.path,
        '/api/v1/manager/locations/truck-1/operations',
      );
      final operationsBody =
          jsonDecode(requests[0].body) as Map<String, dynamic>;
      expect(operationsBody['capacityPerSlot'], 20);
      expect(operationsBody['hours'], {
        'Monday': [
          {'open': '09:00', 'close': '17:00'},
        ],
      });
      expect(requests[1].method, 'PUT');
      expect(
        requests[1].url.path,
        '/api/v1/manager/locations/truck-1/position',
      );
      expect(jsonDecode(requests[1].body)['serviceAvailability'], 'paused');
    },
  );
}
