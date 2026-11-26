import 'dart:convert';

import 'package:digital_restaurant_system/app.dart';
import 'package:digital_restaurant_system/shared/auth/auth.dart';
import 'package:digital_restaurant_system/shared/data/api_config.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  testWidgets('root app exposes customer, staff, and manager portals', (
    tester,
  ) async {
    await tester.pumpWidget(
      RestaurantApp(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
      ),
    );

    expect(find.text('Digital Restaurant System'), findsOneWidget);
    expect(find.text('Customer'), findsOneWidget);
    expect(find.text('Staff'), findsOneWidget);
    expect(find.text('Manager'), findsOneWidget);
  });

  testWidgets('staff portal requires authentication and location access', (
    tester,
  ) async {
    final authenticator = _RecordingWorkspaceAuthenticator();
    await tester.pumpWidget(
      RestaurantApp(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
        workspaceAuthenticator: authenticator,
      ),
    );

    await tester.tap(
      find.descendant(
        of: find.byKey(const Key('staff-portal')),
        matching: find.text('Open'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Staff sign in'), findsOneWidget);
    expect(find.text('Authorized staff access'), findsNothing);

    await tester.enterText(
      find.byKey(const Key('workspace-location-field')),
      'restaurant-1',
    );
    await tester.enterText(
      find.byKey(const Key('workspace-token-field')),
      'test-access-token',
    );
    await tester.tap(find.byKey(const Key('workspace-sign-in')));
    await tester.pumpAndSettle();

    expect(authenticator.requestedRole, WorkspaceRole.staff);
    expect(authenticator.requestedLocation, 'restaurant-1');
    expect(find.text('Authorized staff access'), findsOneWidget);
    expect(find.text('restaurant-1'), findsOneWidget);

    await tester.tap(find.byKey(const Key('staff-sign-out')));
    await tester.pumpAndSettle();
    expect(find.text('Staff sign in'), findsOneWidget);
  });

  testWidgets('manager portal opens only through the manager entry flow', (
    tester,
  ) async {
    final authenticator = _RecordingWorkspaceAuthenticator();
    await tester.pumpWidget(
      RestaurantApp(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
        workspaceAuthenticator: authenticator,
      ),
    );

    final managerPortal = find.byKey(const Key('manager-portal'));
    await tester.ensureVisible(managerPortal);
    await tester.pumpAndSettle();
    await tester.tap(
      find.descendant(of: managerPortal, matching: find.text('Open')),
    );
    await tester.pumpAndSettle();
    expect(find.text('Manager sign in'), findsOneWidget);

    await tester.enterText(
      find.byKey(const Key('workspace-location-field')),
      'truck-1',
    );
    await tester.enterText(
      find.byKey(const Key('workspace-token-field')),
      'manager-access-token',
    );
    await tester.tap(find.byKey(const Key('workspace-sign-in')));
    await tester.pumpAndSettle();

    expect(authenticator.requestedRole, WorkspaceRole.manager);
    expect(authenticator.requestedLocation, 'truck-1');
    expect(find.text('Authorized manager access'), findsOneWidget);
    expect(find.text('truck-1'), findsOneWidget);
  });

  testWidgets(
    'checkout submits separate ingredient choices for the same meal',
    (tester) async {
      tester.view.physicalSize = const Size(402, 874);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      List<dynamic>? submittedItems;
      Object? submittedNotifications;
      final client = MockClient((request) async {
        final path = request.url.path;
        final Object data;
        if (path.endsWith('/locations')) {
          data = [
            {
              'id': 'restaurant',
              'name': 'Main Restaurant',
              'type': 'restaurant',
              'serviceAvailability': 'open',
              'serviceModes': ['pickup'],
            },
          ];
        } else if (path.endsWith('/menu')) {
          data = [
            {
              'id': 'burger',
              'name': 'Burger',
              'available': true,
              'price': {'amountMinor': 1000, 'currency': 'USD'},
              'options': [
                {
                  'id': 'size',
                  'name': 'Size',
                  'required': true,
                  'choices': [
                    {'id': 'single', 'name': 'Single'},
                  ],
                },
                {
                  'id': 'toppings',
                  'name': 'Toppings',
                  'choices': [
                    {
                      'id': 'bacon',
                      'name': 'Bacon',
                      'priceAdjustment': {
                        'amountMinor': 150,
                        'currency': 'USD',
                      },
                    },
                  ],
                },
              ],
            },
          ];
        } else {
          expect(path, '/api/v1/orders');
          expect(request.method, 'POST');
          expect(
            request.headers['idempotency-key']!.length,
            greaterThanOrEqualTo(16),
          );
          final payload = jsonDecode(request.body) as Map<String, dynamic>;
          submittedItems = payload['items'] as List;
          submittedNotifications = payload['notifications'];
          return http.Response('{"detail":"Test stops before payment"}', 422);
        }
        return http.Response(
          jsonEncode(data),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      await http.runWithClient(() async {
        await tester.pumpWidget(
          RestaurantApp(
            config: ApiConfig(
              baseUri: Uri.parse('http://localhost:8000/api/v1'),
            ),
            liveUpdatesEnabled: false,
          ),
        );
        await tester.tap(
          find.descendant(
            of: find.byKey(const Key('customer-portal')),
            matching: find.text('Open'),
          ),
        );
        await tester.pumpAndSettle();
        await tester.tap(find.text('Main Restaurant'));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);

        await tester.tap(find.text('Customize'));
        await tester.pumpAndSettle();
        final addButton = find.widgetWithText(
          FilledButton,
          r'Add to Cart · $10.00',
        );
        expect(tester.widget<FilledButton>(addButton).onPressed, isNull);
        await tester.tap(find.text('Single'));
        await tester.tap(find.text(r'Bacon (+$1.50)'));
        await tester.pumpAndSettle();
        await tester.tap(find.text(r'Add to Cart · $11.50'));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Customize'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Single'));
        await tester.pumpAndSettle();
        await tester.tap(addButton);
        await tester.pumpAndSettle();

        await tester.tap(find.text('Checkout (2 items)'));
        await tester.pumpAndSettle();
        expect(find.text('1× Burger'), findsNWidgets(2));
        expect(find.text('Single, Bacon\n\$11.50'), findsOneWidget);
        expect(find.text('Amount due before payment'), findsOneWidget);
        expect(find.text(r'$21.50'), findsNWidgets(2));
        expect(find.text('Email updates'), findsOneWidget);
        expect(find.text('Text updates'), findsOneWidget);
        await tester.ensureVisible(find.text('As soon as possible'));
        await tester.tap(find.text('As soon as possible'));
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('scheduled-time')), findsOneWidget);
        final emailUpdates = find.text('Email updates');
        await tester.ensureVisible(emailUpdates);
        await tester.tap(emailUpdates);
        await tester.pumpAndSettle();
        await tester.ensureVisible(find.text('Place Order'));
        await tester.tap(find.text('Place Order'));
        await tester.pumpAndSettle();
        expect(
          find.text('Enter an email address for order updates.'),
          findsOneWidget,
        );
        expect(submittedItems, isNull);
        final emailField = find.byKey(const Key('order-notification-email'));
        await tester.ensureVisible(emailField);
        await tester.enterText(emailField, 'guest@example.test');
        await tester.ensureVisible(find.text('Place Order'));
        await tester.tap(find.text('Place Order'));
        await tester.pumpAndSettle();
        expect(submittedNotifications, {
          'channels': ['email'],
          'email': 'guest@example.test',
        });
        expect(submittedItems, [
          {
            'menuItemId': 'burger',
            'quantity': 1,
            'unitPriceMinor': 1000,
            'optionIds': ['single', 'bacon'],
          },
          {
            'menuItemId': 'burger',
            'quantity': 1,
            'unitPriceMinor': 1000,
            'optionIds': ['single'],
          },
        ]);
      }, () => client);
    },
  );

  testWidgets('truck pickup refreshes availability and confirms a move', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    var positionStale = true;
    var latitude = 41.8835;
    var orderPosts = 0;
    final client = MockClient((request) async {
      final Object data;
      switch (request.url.path) {
        case '/api/v1/locations':
          data = [
            {
              'id': 'main-truck',
              'name': 'Main Street Food Truck',
              'type': 'food_truck',
              'serviceAvailability': positionStale ? 'unavailable' : 'open',
              'locationStale': positionStale,
              'locationUpdatedAt': '2026-11-26T19:00:00Z',
              'coordinates': {'latitude': latitude, 'longitude': -87.62},
            },
          ];
        case '/api/v1/locations/main-truck/menu':
          data = [
            {
              'id': 'burger',
              'name': 'Burger',
              'available': !positionStale,
              'price': {'amountMinor': 1000, 'currency': 'USD'},
              'options': [],
            },
          ];
        case '/api/v1/orders':
          expect(request.method, 'POST');
          expect(jsonDecode(request.body)['locationId'], 'main-truck');
          orderPosts++;
          return http.Response('{"detail":"Test stops before payment"}', 422);
        default:
          throw StateError('Unexpected request to ${request.url.path}');
      }
      return http.Response(jsonEncode(data), 200);
    });

    await http.runWithClient(() async {
      await tester.pumpWidget(
        RestaurantApp(
          config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
          liveUpdatesEnabled: false,
        ),
      );
      await tester.tap(
        find.descendant(
          of: find.byKey(const Key('customer-portal')),
          matching: find.text('Open'),
        ),
      );
      await tester.pumpAndSettle();
      final truck = find.text('Main Street Food Truck');
      expect(find.textContaining('Last reported position'), findsOneWidget);
      expect(find.textContaining('Current position'), findsNothing);
      await tester.tap(truck);
      await tester.pumpAndSettle();
      expect(find.text('Unavailable'), findsOneWidget);
      await tester.tap(find.byIcon(Icons.arrow_back));
      await tester.pumpAndSettle();

      positionStale = false;
      await tester.tap(find.byTooltip('Refresh locations'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Current position'), findsOneWidget);
      await tester.tap(truck);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Add to Cart'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Checkout (1 items)'));
      await tester.pumpAndSettle();

      final placeOrder = find.text('Place Order');
      positionStale = true;
      await tester.ensureVisible(placeOrder);
      await tester.tap(placeOrder);
      await tester.pumpAndSettle();
      expect(
        find.textContaining('currently unavailable for pickup'),
        findsOneWidget,
      );
      expect(orderPosts, 0);

      positionStale = false;
      latitude = 41.887;
      await tester.ensureVisible(placeOrder);
      await tester.tap(placeOrder);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      expect(find.text('Pickup location changed'), findsOneWidget);
      expect(find.textContaining('41.8870'), findsOneWidget);
      expect(orderPosts, 0);
      await tester.tap(find.text('Use updated location'));
      await tester.pumpAndSettle();
      expect(orderPosts, 1);
    }, () => client);
  });

  testWidgets('direct tracking link opens a scrollable meal tracker', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 430);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    var requests = 0;
    final client = MockClient((request) async {
      expect(request.url.path, '/api/v1/orders/order-123');
      expect(request.headers['x-order-access-token'], 'guest-token');
      requests++;
      return http.Response(
        jsonEncode({
          'id': 'order-123',
          'locationId': 'restaurant-1',
          'fulfillmentMethod': 'pickup',
          'status': requests == 1 ? 'preparing' : 'ready_for_pickup',
          'items': [
            {
              'menuItemId': 'pizza-1',
              'quantity': 1,
              'name': 'Garden Pizza',
              'prepSteps': [
                {
                  'step': 'Packaging meal',
                  'sequence': 3,
                  'estimatedMinutes': 2,
                  'status': requests == 1 ? 'in_progress' : 'completed',
                },
              ],
            },
          ],
          'total': {'amountMinor': 1299, 'currency': 'USD'},
          'updatedAt': '2026-11-02T19:10:00Z',
          'estimatedFulfillmentAt': '2026-11-02T19:25:00Z',
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    });

    await http.runWithClient(() async {
      await tester.pumpWidget(
        RestaurantApp(
          config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
          liveUpdatesEnabled: false,
        ),
      );
      final navigator = tester.state<NavigatorState>(find.byType(Navigator));
      navigator.pushNamed<void>('/track/order-123/guest-token');
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.text('Track order'), findsOneWidget);
      expect(
        find.text('Live updates unavailable — refresh is available'),
        findsOneWidget,
      );
      expect(find.textContaining('Estimated fulfillment:'), findsOneWidget);

      final packaging = find.text('Packaging meal');
      await tester.ensureVisible(packaging);
      await tester.pumpAndSettle();
      expect(packaging.hitTestable(), findsOneWidget);
      expect(find.text('est. 2 min').hitTestable(), findsOneWidget);

      await tester.tap(find.byTooltip('Refresh order status'));
      await tester.pumpAndSettle();
      expect(requests, 2);
      expect(find.text('Preparing'), findsOneWidget);
      expect(find.text('Ready for pickup'), findsNWidgets(2));
      expect(tester.takeException(), isNull);

      await tester.tap(find.byTooltip('Close tracker'));
      await tester.pumpAndSettle();
      expect(find.text('Digital Restaurant System'), findsOneWidget);
    }, () => client);
  });

  testWidgets('customer enters an active dine-in table and uses its services', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1200, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var orderSubmitted = false;
    var serviceRequested = false;
    final client = MockClient((request) async {
      final path = request.url.path;
      if (path.endsWith('/locations')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'restaurant-1',
              'name': 'Main Restaurant',
              'type': 'restaurant',
              'serviceAvailability': 'open',
            },
          ]),
          200,
        );
      }
      if (path.endsWith('/locations/restaurant-1/menu')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'pizza-1',
              'name': 'Garden Pizza',
              'available': true,
              'price': {'amountMinor': 1299, 'currency': 'USD'},
              'options': [],
            },
          ]),
          200,
        );
      }
      if (path.endsWith('/tables/table-1/orders')) {
        orderSubmitted = true;
        return http.Response(
          jsonEncode({'id': 'dine-order-1', 'status': 'pending_payment'}),
          201,
        );
      }
      if (path.endsWith('/tables/table-1/service-requests')) {
        serviceRequested = true;
        return http.Response(
          jsonEncode({
            'id': 'request-1',
            'tableId': 'table-1',
            'requestType': 'server',
            'status': 'open',
          }),
          201,
        );
      }
      if (path.endsWith('/tables/table-1/bill')) {
        return http.Response(
          jsonEncode({
            'tableId': 'table-1',
            'settled': !orderSubmitted,
            'subtotal': {
              'amountMinor': orderSubmitted ? 1299 : 0,
              'currency': 'USD',
            },
            'tax': {'amountMinor': 0, 'currency': 'USD'},
            'amountDueBeforeTip': {
              'amountMinor': orderSubmitted ? 1299 : 0,
              'currency': 'USD',
            },
            'lines': orderSubmitted
                ? [
                    {
                      'name': 'Garden Pizza',
                      'quantity': 1,
                      'lineTotal': {'amountMinor': 1299, 'currency': 'USD'},
                    },
                  ]
                : [],
          }),
          200,
        );
      }
      return http.Response('Not found', 404);
    });

    await http.runWithClient(() async {
      await tester.pumpWidget(
        RestaurantApp(
          config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
          liveUpdatesEnabled: false,
        ),
      );
      await tester.tap(
        find.descendant(
          of: find.byKey(const Key('customer-portal')),
          matching: find.text('Open'),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Main Restaurant'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Dine in'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byType(TextFormField), 'table-1');
      await tester.tap(find.text('Continue'));
      await tester.pumpAndSettle();
      expect(find.text('Table table-1 menu'), findsOneWidget);

      await tester.tap(find.text('Add item'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Review table order'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Send order to kitchen'));
      await tester.pumpAndSettle();
      expect(orderSubmitted, isTrue);

      await tester.tap(find.byTooltip('Request assistance'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byType(TextFormField),
        'Please bring an extra napkin.',
      );
      await tester.tap(find.text('Notify staff'));
      await tester.pumpAndSettle();
      expect(serviceRequested, isTrue);
      expect(
        find.textContaining('is open and waiting for staff'),
        findsOneWidget,
      );

      await tester.tap(find.byTooltip('Back to dine-in menu'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('View bill'));
      await tester.pumpAndSettle();
      expect(find.text('Table bill'), findsOneWidget);
      expect(find.text('Garden Pizza'), findsOneWidget);
      expect(find.text('Optional tip'), findsOneWidget);
      expect(find.text('20%'), findsOneWidget);
    }, () => client);
  });
}

final class _RecordingWorkspaceAuthenticator implements WorkspaceAuthenticator {
  WorkspaceRole? requestedRole;
  String? requestedLocation;

  @override
  Future<WorkspaceSession> authenticate({
    required WorkspaceRole role,
    required String locationId,
    required String accessToken,
  }) async {
    requestedRole = role;
    requestedLocation = locationId;
    return WorkspaceSession(
      subject: 'staff-123',
      role: role,
      locationId: locationId,
      accessToken: accessToken,
    );
  }
}
