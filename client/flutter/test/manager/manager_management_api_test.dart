import 'dart:convert';

import 'package:digital_restaurant_system/manager/manager.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('loads and updates only the authenticated assigned location', () async {
    final requests = <http.Request>[];
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
      accessTokenProvider: () async => 'manager-token',
      httpClient: MockClient((request) async {
        requests.add(request);
        expect(request.headers['authorization'], 'Bearer manager-token');
        if (request.url.path.endsWith('/operations')) {
          return http.Response(jsonEncode(_operationsJson()), 200);
        }
        if (request.url.path.endsWith('/menu') && request.method == 'GET') {
          return http.Response(jsonEncode([_menuJson()]), 200);
        }
        if (request.url.path.endsWith('/menu') && request.method == 'PUT') {
          return http.Response(request.body, 200);
        }
        if (request.url.path.endsWith('/staff/staff-2/locations')) {
          return http.Response(
            jsonEncode([
              {
                'locationId': 'truck-1',
                'role': 'staff',
                'grantedAt': '2026-11-21T12:00:00Z',
                'revokedAt': null,
              },
            ]),
            200,
          );
        }
        return http.Response('Not found', 404);
      }),
    );
    final api = ManagerManagementApi(client);

    final operations = await api.loadOperations('truck-1');
    expect(operations.locationId, 'truck-1');
    expect(operations.maxConcurrentOrders, 12);
    expect(operations.hours.first.opensAt.wireValue, '09:00');

    final menu = await api.loadMenu('truck-1');
    final updated = menu.single.copyWith(amountMinor: 1450, available: false);
    await api.saveMenu('truck-1', [updated]);
    final assignments = await api.updateStaffAccess(
      staffId: 'staff-2',
      locationId: 'truck-1',
      role: 'staff',
      granted: true,
    );

    expect(assignments.single.locationId, 'truck-1');
    expect(assignments.single.active, isTrue);
    final menuReadRequest = requests.firstWhere(
      (request) =>
          request.method == 'GET' && request.url.path.endsWith('/menu'),
    );
    expect(menuReadRequest.url.path, '/api/v1/manager/locations/truck-1/menu');
    expect(
      requests.every((request) => !request.url.path.contains('restaurant-2')),
      isTrue,
    );
    final menuRequest = requests.firstWhere(
      (request) =>
          request.method == 'PUT' && request.url.path.endsWith('/menu'),
    );
    final menuBody = jsonDecode(menuRequest.body) as List<dynamic>;
    expect(menuBody.single['price']['amountMinor'], 1450);
    expect(menuBody.single['available'], isFalse);
    final grantRequest = requests.last;
    expect(jsonDecode(grantRequest.body), [
      {'locationId': 'truck-1', 'role': 'staff', 'revoked': false},
    ]);
  });

  test('maps forbidden manager actions to access denial', () async {
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
      httpClient: MockClient(
        (_) async => http.Response(
          jsonEncode({'detail': 'Manager grant was revoked'}),
          403,
        ),
      ),
    );

    await expectLater(
      ManagerManagementApi(client).loadMenu('truck-1'),
      throwsA(isA<OperationalAccessDeniedException>()),
    );
  });
}

Map<String, Object?> _operationsJson() => {
  'id': 'truck-1',
  'name': 'Truck One',
  'type': 'food_truck',
  'serviceAvailability': 'open',
  'serviceModes': ['pickup'],
  'hours': {
    'monday': [
      {'open': '09:00', 'close': '17:00'},
    ],
  },
  'capacityPerSlot': 12,
};

Map<String, Object?> _menuJson() => {
  'id': 'meal-1',
  'name': 'Meal',
  'price': {'amountMinor': 1200, 'currency': 'USD'},
  'available': true,
  'options': <Object?>[],
  'dietaryAttributes': <Object?>[],
};
