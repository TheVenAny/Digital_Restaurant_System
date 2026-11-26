import 'dart:convert';

import 'package:digital_restaurant_system/shared/auth/auth.dart';
import 'package:digital_restaurant_system/shared/data/data.dart';
import 'package:digital_restaurant_system/staff/staff.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  testWidgets('food-truck staff receive and update remote location orders', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final requests = <http.Request>[];
    var statusUpdated = false;
    final client = MockClient((request) async {
      requests.add(request);
      expect(request.headers['authorization'], 'Bearer staff-token');
      if (request.url.path.endsWith('/staff/queue')) {
        expect(request.url.queryParameters['locationId'], 'truck-1');
        return http.Response(jsonEncode([_orderJson()]), 200);
      }
      if (request.url.path.endsWith('/staff/orders/remote-order-1/status')) {
        statusUpdated = true;
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        expect(body['status'], 'preparing');
        return http.Response(jsonEncode(_orderJson(status: 'preparing')), 200);
      }
      return http.Response('Not found', 404);
    });

    await http.runWithClient(() async {
      await tester.pumpWidget(
        MaterialApp(
          home: StaffWorkspaceEntry(
            apiConfig: ApiConfig(
              baseUri: Uri.parse('http://localhost:8000/api/v1'),
            ),
            authenticator: const _StaffAuthenticator(),
            liveUpdatesEnabled: false,
          ),
        ),
      );
      await tester.enterText(
        find.byKey(const Key('workspace-location-field')),
        'truck-1',
      );
      await tester.enterText(
        find.byKey(const Key('workspace-token-field')),
        'staff-token',
      );
      await tester.tap(find.byKey(const Key('workspace-sign-in')));
      await tester.pumpAndSettle();
      expect(find.text('Authorized staff access'), findsOneWidget);

      await tester.tap(find.text('Order queue and kitchen updates'));
      await tester.pumpAndSettle();
      expect(find.text('truck-1 order queue'), findsOneWidget);
      expect(find.textContaining('Remote pickup order'), findsOneWidget);

      await tester.tap(find.text('Order remote-o'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Save status update'));
      await tester.pumpAndSettle();
      expect(statusUpdated, isTrue);
      expect(
        requests.where((request) => request.method == 'POST'),
        hasLength(1),
      );
      expect(
        requests.where(
          (request) => request.url.path.endsWith('/staff/service-requests'),
        ),
        isEmpty,
      );
      expect(find.text('truck-1 order queue'), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Authorized staff access'), findsOneWidget);
    }, () => client);
  });
}

Map<String, Object?> _orderJson({String status = 'accepted'}) => {
  'id': 'remote-order-1',
  'locationId': 'truck-1',
  'fulfillmentMethod': 'pickup',
  'status': status,
  'items': [
    {
      'menuItemId': 'meal-1',
      'name': 'Remote pickup order',
      'quantity': 1,
      'optionIds': <String>[],
      'optionLabels': <String>[],
    },
  ],
  'total': {'amountMinor': 1299, 'currency': 'USD'},
  'updatedAt': '2026-11-21T15:00:00Z',
};

final class _StaffAuthenticator implements WorkspaceAuthenticator {
  const _StaffAuthenticator();

  @override
  Future<WorkspaceSession> authenticate({
    required WorkspaceRole role,
    required String locationId,
    required String accessToken,
  }) async {
    return WorkspaceSession(
      subject: 'staff-1',
      role: role,
      locationId: locationId,
      accessToken: accessToken,
    );
  }
}
