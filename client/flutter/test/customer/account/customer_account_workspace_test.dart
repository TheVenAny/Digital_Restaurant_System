import 'dart:convert';

import 'package:digital_restaurant_system/customer/customer.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  testWidgets(
    'customer account sign-in is optional and can return to guest mode',
    (tester) async {
      String? token;
      late http.Request preferenceRequest;
      final restClient = RestClient(
        config: ApiConfig(baseUri: Uri.parse('https://example.test/api/v1')),
        accessTokenProvider: () async => token,
        httpClient: MockClient((request) async {
          preferenceRequest = request;
          return http.Response(
            jsonEncode({'dietaryPreferences': <String>[], 'updatedAt': null}),
            200,
          );
        }),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: CustomerAccountWorkspace(
            accountApi: CustomerAccountApi(restClient),
            customerApi: CustomerApiClient(restClient: restClient),
            signedIn: false,
            onSignIn: (value) async => token = value,
            onSignOut: () => token = null,
          ),
        ),
      );

      expect(
        find.text(
          'An account is optional. You can return and place a guest order without signing in.',
        ),
        findsOneWidget,
      );
      await tester.enterText(
        find.byKey(const Key('customer-account-token')),
        'customer-token',
      );
      await tester.tap(find.byKey(const Key('customer-account-sign-in')));
      await tester.pumpAndSettle();

      expect(
        preferenceRequest.headers['authorization'],
        'Bearer customer-token',
      );
      expect(find.text('Account tools'), findsOneWidget);
      expect(find.text('Dietary preferences'), findsOneWidget);
      expect(find.text('Order history'), findsOneWidget);
      expect(find.text('Rewards'), findsOneWidget);

      await tester.tap(find.byKey(const Key('customer-account-sign-out')));
      await tester.pumpAndSettle();
      expect(token, isNull);
      expect(find.text('Optional customer sign in'), findsOneWidget);
    },
  );
}
