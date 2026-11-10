import 'dart:convert';

import 'package:digital_restaurant_system/manager/inventory/inventory.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test(
    'adjusts only the requested location inventory with contract payload',
    () async {
      late http.Request request;
      final client = RestClient(
        config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1/')),
        httpClient: MockClient((incoming) async {
          request = incoming;
          return http.Response(
            jsonEncode({
              'ingredientId': 'tomato',
              'ingredientName': 'Tomatoes',
              'locationId': 'location-a',
              'locationName': 'Downtown',
              'quantity': 12,
              'unit': 'lb',
              'lowStockThreshold': 5,
              'updatedAt': '2026-11-09T16:00:00Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }),
      );

      final balance = await InventoryApi(client).adjustInventory(
        locationId: 'location-a',
        ingredientId: 'tomato',
        adjustment: InventoryAdjustmentDraft(
          quantityDelta: 8,
          reason: InventoryMovementReason.receipt,
        ),
      );

      expect(request.method, 'PATCH');
      expect(
        request.url.path,
        '/api/v1/manager/locations/location-a/inventory/tomato',
      );
      expect(jsonDecode(request.body), {
        'quantityDelta': 8.0,
        'reason': 'receipt',
      });
      expect(balance.locationId, 'location-a');
      expect(balance.quantity, 12);
    },
  );

  test('rejects a balance returned for another location', () async {
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1/')),
      httpClient: MockClient(
        (_) async => http.Response(
          jsonEncode({
            'ingredientId': 'tomato',
            'ingredientName': 'Tomatoes',
            'locationId': 'location-b',
            'locationName': 'Uptown',
            'quantity': 1,
            'unit': 'lb',
            'lowStockThreshold': 5,
            'updatedAt': '2026-11-09T16:00:00Z',
          }),
          200,
        ),
      ),
    );

    expect(
      () => InventoryApi(client).adjustInventory(
        locationId: 'location-a',
        ingredientId: 'tomato',
        adjustment: InventoryAdjustmentDraft(quantityDelta: 1),
      ),
      throwsA(isA<FormatException>()),
    );
  });
}
