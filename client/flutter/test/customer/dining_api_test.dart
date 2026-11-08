import 'dart:convert';

import 'package:digital_restaurant_system/customer/dining/dining.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('submits table orders with contract item fields', () async {
    late http.Request capturedRequest;
    final api = _api((request) async {
      capturedRequest = request;
      return http.Response(
        jsonEncode({'id': 'order-1', 'status': 'pending_payment'}),
        201,
      );
    });

    final result = await api.submitTableOrder(
      tableId: 'table 1',
      lines: const [
        DiningCartLine(
          menuItemId: 'item-1',
          name: 'Garden Pizza',
          quantity: 2,
          lineTotal: MenuMoney(amountMinor: 2400, currency: 'USD'),
          selectedOptionIds: ['option-1'],
          notes: 'No olives',
        ),
      ],
    );

    expect(capturedRequest.url.path, '/api/v1/tables/table%201/orders');
    expect(jsonDecode(capturedRequest.body), {
      'items': [
        {
          'menuItemId': 'item-1',
          'quantity': 2,
          'optionIds': ['option-1'],
          'notes': 'No olives',
        },
      ],
    });
    expect(result.orderId, 'order-1');
    expect(result.status, 'pending_payment');
  });

  test('posts assistance requests and preserves open request state', () async {
    late http.Request capturedRequest;
    final api = _api((request) async {
      capturedRequest = request;
      return http.Response(
        jsonEncode({
          'id': 'service-1',
          'tableId': 'table-1',
          'requestType': 'bill',
          'note': 'Please bring the check',
          'status': 'open',
        }),
        201,
      );
    });

    final result = await api.requestService(
      tableId: 'table-1',
      draft: DiningServiceRequestDraft(
        type: DiningServiceRequestType.bill,
        note: ' Please bring the check ',
      ),
    );

    expect(capturedRequest.url.path, '/api/v1/tables/table-1/service-requests');
    expect(jsonDecode(capturedRequest.body), {
      'requestType': 'bill',
      'note': 'Please bring the check',
    });
    expect(result.id, 'service-1');
    expect(result.status, 'open');
  });

  test(
    'loads itemized table bills and starts checkout with a stable key',
    () async {
      final requests = <http.Request>[];
      final api = _api((request) async {
        requests.add(request);
        if (request.method == 'GET') {
          return http.Response(
            jsonEncode({
              'tableId': 'table-1',
              'settled': false,
              'subtotal': {'amountMinor': 1000, 'currency': 'USD'},
              'tax': {'amountMinor': 80, 'currency': 'USD'},
              'amountDueBeforeTip': {'amountMinor': 1080, 'currency': 'USD'},
              'lines': [
                {
                  'name': 'Garden Pizza',
                  'quantity': 1,
                  'lineTotal': {'amountMinor': 1000, 'currency': 'USD'},
                },
              ],
            }),
            200,
          );
        }
        return http.Response(
          jsonEncode({
            'tableId': 'table-1',
            'status': 'checkout_started',
            'paymentAction': {
              'type': 'checkout_redirect',
              'redirectUrl': 'https://pay.example/checkout',
            },
          }),
          202,
        );
      });

      final bill = await api.loadTableBill('table-1');
      final checkout = await api.checkoutTableBill(
        tableId: 'table-1',
        tip: const MenuMoney(amountMinor: 200, currency: 'USD'),
        idempotencyKey: 'stable-checkout-key-0001',
      );

      expect(bill.lines.single.name, 'Garden Pizza');
      expect(bill.amountDueBeforeTip.formatted, r'$10.80');
      expect(requests[0].url.path, '/api/v1/tables/table-1/bill');
      expect(requests[1].url.path, '/api/v1/tables/table-1/bill/checkout');
      expect(
        requests[1].headers['Idempotency-Key'],
        'stable-checkout-key-0001',
      );
      expect(jsonDecode(requests[1].body), {
        'tip': {'amountMinor': 200, 'currency': 'USD'},
      });
      expect(checkout.status, 'checkout_started');
      expect(checkout.redirectUri?.host, 'pay.example');
    },
  );

  test('parses location-scoped live service-request updates', () {
    final event = ApiEvent.fromJson({
      'eventId': 'event-1',
      'eventType': 'service_request.updated',
      'occurredAt': '2026-11-08T19:00:00Z',
      'resource': {
        'kind': 'service_request',
        'id': 'request-1',
        'locationId': 'location-1',
      },
      'data': {
        'requestId': 'request-1',
        'tableId': 'table-1',
        'status': 'handled',
      },
    });

    final update = DiningServiceRequestUpdate.fromEvent(event);
    expect(update.statusMessage, 'Your request has been handled.');
    expect(event.resource.locationId, 'location-1');
    expect(
      ApiResource.fromJson({
        'kind': 'service_requests',
        'id': 'location-1',
        'locationId': 'location-1',
      }).toJson(),
      {
        'kind': 'service_requests',
        'id': 'location-1',
        'locationId': 'location-1',
      },
    );
  });
}

DiningApiClient _api(
  Future<http.Response> Function(http.Request request) handler,
) {
  return DiningApiClient(
    restClient: RestClient(
      config: ApiConfig(
        baseUri: Uri.parse('https://restaurant.example/api/v1'),
      ),
      httpClient: MockClient(handler),
    ),
  );
}
