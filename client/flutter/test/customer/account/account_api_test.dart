import 'dart:convert';

import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  RestClient clientFor(http.Response Function(http.Request) handler) {
    return RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1/')),
      httpClient: MockClient((request) async => handler(request)),
    );
  }

  test(
    'saves dietary preferences and decodes the authoritative snapshot',
    () async {
      late http.Request request;
      final api = CustomerAccountApi(
        clientFor((incoming) {
          request = incoming;
          return http.Response(
            jsonEncode({
              'dietaryPreferences': ['vegan', 'gluten_aware'],
              'updatedAt': '2026-11-09T16:00:00Z',
            }),
            200,
          );
        }),
      );

      final saved = await api.savePreferences(
        CustomerPreferenceDraft({
          DietaryPreference.vegan,
          DietaryPreference.glutenAware,
        }),
      );

      expect(request.method, 'PUT');
      expect(request.url.path, '/api/v1/customers/me/preferences');
      expect(saved.dietaryPreferences, {
        DietaryPreference.vegan,
        DietaryPreference.glutenAware,
      });
    },
  );

  test('loads saved preferences and reward eligibility', () async {
    final requests = <http.Request>[];
    final client = RestClient(
      config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1/')),
      accessTokenProvider: () async => 'customer-token',
      httpClient: MockClient((request) async {
        requests.add(request);
        if (request.url.path.endsWith('/preferences')) {
          return http.Response(
            jsonEncode({
              'dietaryPreferences': ['vegetarian'],
              'updatedAt': '2026-11-21T12:00:00Z',
            }),
            200,
          );
        }
        return http.Response(
          jsonEncode({
            'pointsBalance': 120,
            'enrolled': true,
            'offers': [
              {
                'id': 'reward-1',
                'name': 'Five dollars off',
                'description': 'Account reward',
                'pointsCost': 0,
                'eligible': true,
              },
            ],
          }),
          200,
        );
      }),
    );
    final api = CustomerAccountApi(client);

    final preferences = await api.loadPreferences();
    final rewards = await api.loadRewards();

    expect(preferences.dietaryPreferences, {DietaryPreference.vegetarian});
    expect(rewards.pointsBalance, 120);
    expect(rewards.offers.single.eligible, isTrue);
    expect(
      requests.every(
        (request) =>
            request.headers['authorization'] == 'Bearer customer-token',
      ),
      isTrue,
    );
  });

  test('loads signed-in customer order history', () async {
    final api = CustomerAccountApi(
      clientFor(
        (_) => http.Response(
          jsonEncode([
            {
              'id': 'order-1',
              'locationName': 'Downtown',
              'placedAt': '2026-11-08T18:00:00Z',
              'status': 'completed',
              'total': {'amountMinor': 1450, 'currency': 'USD'},
              'items': [
                {'name': 'Rice bowl'},
              ],
            },
          ]),
          200,
        ),
      ),
    );

    final orders = await api.loadOrderHistory();

    expect(orders.single.id, 'order-1');
    expect(orders.single.itemNames, ['Rice bowl']);
    expect(orders.single.total.amountMinor, 1450);
  });

  test(
    'uses server-calculated reward total without client recalculation',
    () async {
      late http.Request request;
      final api = CustomerAccountApi(
        clientFor((incoming) {
          request = incoming;
          return http.Response(
            jsonEncode({
              'id': 'order-1',
              'subtotal': {'amountMinor': 2500, 'currency': 'USD'},
              'rewardDiscount': {'amountMinor': 775, 'currency': 'USD'},
              'total': {'amountMinor': 1725, 'currency': 'USD'},
              'appliedRewardId': 'reward-7',
            }),
            200,
          );
        }),
      );

      final summary = await api.applyReward(
        orderId: 'order-1',
        rewardId: 'reward-7',
      );

      expect(request.method, 'PUT');
      expect(request.url.path, '/api/v1/orders/order-1/rewards');
      expect(jsonDecode(request.body), {'rewardId': 'reward-7'});
      expect(summary.total.amountMinor, 1725);
      expect(summary.rewardDiscount.amountMinor, 775);
    },
  );
}
