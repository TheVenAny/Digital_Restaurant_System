import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import 'customer/customer.dart';
import 'customer/menu/meal_customization_dialog.dart';
import 'manager/manager.dart';
import 'shared/auth/auth.dart';
import 'shared/data/data.dart';
import 'staff/staff.dart';

/// Root application shell for customer, staff, and manager experiences.
class RestaurantApp extends StatelessWidget {
  const RestaurantApp({
    required this.config,
    this.workspaceAuthenticator = const JwtClaimWorkspaceAuthenticator(),
    this.liveUpdatesEnabled = true,
    super.key,
  });

  final ApiConfig config;
  final WorkspaceAuthenticator workspaceAuthenticator;
  final bool liveUpdatesEnabled;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Digital Restaurant System',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF8A3B12)),
        useMaterial3: true,
      ),
      home: PortalHomeScreen(
        apiConfig: config,
        workspaceAuthenticator: workspaceAuthenticator,
        liveUpdatesEnabled: liveUpdatesEnabled,
      ),
      onGenerateRoute: (settings) => _generateRoute(settings),
    );
  }

  Route<dynamic>? _generateRoute(RouteSettings settings) {
    // Handle private order access URLs like /track/order-id/token
    if (settings.name?.startsWith('/track/') == true) {
      final parts = settings.name!
          .split('/')
          .where((p) => p.isNotEmpty)
          .toList();
      if (parts.length >= 3) {
        final orderId = parts[1];
        final token = parts[2];
        return MaterialPageRoute(
          builder: (_) => _PrivateOrderTrackingRoute(
            apiConfig: config,
            orderId: orderId,
            trackingToken: token,
            liveUpdatesEnabled: liveUpdatesEnabled,
          ),
        );
      }
    }
    return null;
  }
}

class PortalHomeScreen extends StatelessWidget {
  const PortalHomeScreen({
    required this.apiConfig,
    required this.workspaceAuthenticator,
    required this.liveUpdatesEnabled,
    super.key,
  });

  final ApiConfig apiConfig;
  final WorkspaceAuthenticator workspaceAuthenticator;
  final bool liveUpdatesEnabled;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1000),
            child: ListView(
              padding: const EdgeInsets.all(24),
              children: [
                const Icon(Icons.restaurant_menu, size: 72),
                const SizedBox(height: 16),
                Text(
                  'Digital Restaurant System',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const SizedBox(height: 8),
                Text(
                  'Choose the workspace you want to open.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyLarge,
                ),
                const SizedBox(height: 28),
                Wrap(
                  spacing: 16,
                  runSpacing: 16,
                  alignment: WrapAlignment.center,
                  children: [
                    _PortalCard(
                      key: const Key('customer-portal'),
                      icon: Icons.shopping_bag_outlined,
                      title: 'Customer',
                      description:
                          'Browse locations, menus, orders, and account tools.',
                      onOpen: () => _openWorkspace(context, 'Customer'),
                    ),
                    _PortalCard(
                      key: const Key('staff-portal'),
                      icon: Icons.room_service_outlined,
                      title: 'Staff',
                      description:
                          'Open authorized order and table-service tools.',
                      onOpen: () => _openWorkspace(context, 'Staff'),
                    ),
                    _PortalCard(
                      key: const Key('manager-portal'),
                      icon: Icons.manage_accounts_outlined,
                      title: 'Manager',
                      description:
                          'Open location operations and inventory tools.',
                      onOpen: () => _openWorkspace(context, 'Manager'),
                    ),
                  ],
                ),
                const SizedBox(height: 28),
                Text(
                  'API: ${apiConfig.baseUri}',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _openWorkspace(BuildContext context, String role) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => _WorkspaceScreen(
          role: role,
          apiConfig: apiConfig,
          workspaceAuthenticator: workspaceAuthenticator,
          liveUpdatesEnabled: liveUpdatesEnabled,
        ),
      ),
    );
  }
}

class _PortalCard extends StatelessWidget {
  const _PortalCard({
    required this.icon,
    required this.title,
    required this.description,
    required this.onOpen,
    super.key,
  });

  final IconData icon;
  final String title;
  final String description;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 280,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 40),
              const SizedBox(height: 14),
              Text(title, style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              Text(description),
              const SizedBox(height: 18),
              FilledButton(onPressed: onOpen, child: const Text('Open')),
            ],
          ),
        ),
      ),
    );
  }
}

class _WorkspaceScreen extends StatelessWidget {
  const _WorkspaceScreen({
    required this.role,
    required this.apiConfig,
    required this.workspaceAuthenticator,
    required this.liveUpdatesEnabled,
  });

  final String role;
  final ApiConfig apiConfig;
  final WorkspaceAuthenticator workspaceAuthenticator;
  final bool liveUpdatesEnabled;

  @override
  Widget build(BuildContext context) {
    return switch (role) {
      'Customer' => _CustomerWorkspace(
        apiConfig: apiConfig,
        liveUpdatesEnabled: liveUpdatesEnabled,
      ),
      'Staff' => StaffWorkspaceEntry(
        apiConfig: apiConfig,
        authenticator: workspaceAuthenticator,
        liveUpdatesEnabled: liveUpdatesEnabled,
      ),
      'Manager' => ManagerWorkspaceEntry(
        apiConfig: apiConfig,
        authenticator: workspaceAuthenticator,
        liveUpdatesEnabled: liveUpdatesEnabled,
      ),
      _ => _UnknownRoleScreen(role: role),
    };
  }
}

class _CustomerWorkspace extends StatefulWidget {
  const _CustomerWorkspace({
    required this.apiConfig,
    required this.liveUpdatesEnabled,
  });

  final ApiConfig apiConfig;
  final bool liveUpdatesEnabled;

  @override
  State<_CustomerWorkspace> createState() => _CustomerWorkspaceState();
}

class _CustomerWorkspaceState extends State<_CustomerWorkspace> {
  String? _customerAccessToken;
  late final RestClient _restClient;
  RecoveringWebSocketClient? _websocketClient;
  late final CustomerApiClient _apiClient;
  late final DiningApiClient _diningApiClient;
  late final CustomerAccountApi _accountApi;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(
      config: widget.apiConfig,
      accessTokenProvider: () async => _customerAccessToken,
    );
    if (widget.liveUpdatesEnabled) {
      _websocketClient = RecoveringWebSocketClient(
        config: widget.apiConfig,
        // The tracker performs an authenticated REST refresh as soon as the
        // reconnect reaches `connected`, before presenting live state as current.
        reloadFromRest: (_) async {},
      );
    }
    _apiClient = CustomerApiClient(
      restClient: _restClient,
      websocketClient: _websocketClient,
    );
    _diningApiClient = DiningApiClient(
      restClient: _restClient,
      websocketClient: _websocketClient,
    );
    _accountApi = CustomerAccountApi(_restClient);
  }

  @override
  void dispose() {
    if (_websocketClient case final websocket?) {
      unawaited(websocket.dispose());
    }
    _restClient.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Customer'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.of(context).pop(),
        ),
        actions: [
          IconButton(
            key: const Key('customer-account'),
            tooltip: _customerAccessToken == null
                ? 'Optional account sign in'
                : 'Customer account',
            onPressed: _openAccount,
            icon: Icon(
              _customerAccessToken == null
                  ? Icons.person_outline
                  : Icons.account_circle,
            ),
          ),
        ],
      ),
      body: _CustomerContent(
        apiClient: _apiClient,
        diningApiClient: _diningApiClient,
        accountApi: _accountApi,
        accountSignedIn: _customerAccessToken != null,
      ),
    );
  }

  void _openAccount() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => CustomerAccountWorkspace(
          accountApi: _accountApi,
          customerApi: _apiClient,
          signedIn: _customerAccessToken != null,
          onSignIn: (token) async {
            setState(() => _customerAccessToken = token);
          },
          onSignOut: () => setState(() => _customerAccessToken = null),
        ),
      ),
    );
  }
}

class _CustomerContent extends StatefulWidget {
  const _CustomerContent({
    required this.apiClient,
    required this.diningApiClient,
    required this.accountApi,
    required this.accountSignedIn,
  });

  final CustomerApiClient apiClient;
  final DiningApiClient diningApiClient;
  final CustomerAccountApi accountApi;
  final bool accountSignedIn;

  @override
  State<_CustomerContent> createState() => _CustomerContentState();
}

class _CustomerContentState extends State<_CustomerContent> {
  List<RestaurantLocation>? _locations;
  String? _error;
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _loadLocations();
  }

  Future<void> _loadLocations() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final locations = await widget.apiClient.loadLocations();
      if (!mounted) return;
      setState(() {
        _locations = locations;
        _isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _openLocation(RestaurantLocation selected) async {
    if (_isLoading) return;
    setState(() => _isLoading = true);
    try {
      final locations = await widget.apiClient.loadLocations();
      if (!mounted) return;
      final location = locations
          .where((item) => item.id == selected.id)
          .firstOrNull;
      if (location == null) {
        setState(() {
          _locations = locations;
          _isLoading = false;
        });
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('${selected.name} is no longer listed.')),
        );
        return;
      }

      final menu = await widget.apiClient.loadMenu(location.id);
      if (!mounted) return;
      setState(() {
        _locations = locations;
        _isLoading = false;
      });
      final navigator = Navigator.of(context);
      await navigator.push<void>(
        MaterialPageRoute<void>(
          builder: (_) => _CustomerOrderFlow(
            apiClient: widget.apiClient,
            diningApiClient: widget.diningApiClient,
            accountApi: widget.accountSignedIn ? widget.accountApi : null,
            location: location,
            menu: menu,
            onBackToLocations: () => navigator.pop(),
          ),
        ),
      );
      if (mounted) await _loadLocations();
    } catch (e) {
      if (!mounted) return;
      setState(() => _isLoading = false);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Failed to load menu: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_error != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, size: 48),
            const SizedBox(height: 16),
            Text('Error: $_error'),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: _loadLocations,
              child: const Text('Retry'),
            ),
          ],
        ),
      );
    }

    return LocationSelectionScreen(
      locations: _locations ?? const [],
      onLocationSelected: _openLocation,
      onRetry: _loadLocations,
    );
  }
}

class _UnknownRoleScreen extends StatelessWidget {
  const _UnknownRoleScreen({required this.role});

  final String role;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Error')),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, size: 48),
            const SizedBox(height: 16),
            Text('Unknown role: $role'),
          ],
        ),
      ),
    );
  }
}

/// Customer order flow: menu browsing, cart management, checkout, and tracking.
class _CustomerOrderFlow extends StatefulWidget {
  const _CustomerOrderFlow({
    required this.apiClient,
    required this.diningApiClient,
    required this.accountApi,
    required this.location,
    required this.menu,
    required this.onBackToLocations,
  });

  final CustomerApiClient apiClient;
  final DiningApiClient diningApiClient;
  final CustomerAccountApi? accountApi;
  final RestaurantLocation location;
  final List<CustomerMenuItem> menu;
  final VoidCallback onBackToLocations;

  @override
  State<_CustomerOrderFlow> createState() => _CustomerOrderFlowState();
}

class _CustomerOrderFlowState extends State<_CustomerOrderFlow> {
  final List<_CartLine> _cart = [];

  /// Current stage of the flow.
  late _OrderFlowStage _stage;
  late RestaurantLocation _location;

  /// Order access after successful payment.
  PrivateOrderAccess? _orderAccess;

  /// Provider-hosted checkout information returned for the submitted order.
  HostedPaymentViewData? _hostedPayment;

  /// Error from order submission or payment processing.
  String? _submitError;

  /// Whether an order is currently being submitted.
  bool _isSubmitting = false;

  @override
  void initState() {
    super.initState();
    _stage = _OrderFlowStage.browsing;
    _location = widget.location;
  }

  Future<void> _addToCart(CustomerMenuItem item) async {
    final choices = item.options.isEmpty
        ? const <MenuOptionChoice>[]
        : await showDialog<List<MenuOptionChoice>>(
            context: context,
            builder: (_) => MealCustomizationDialog(item: item),
          );
    if (!mounted || choices == null) return;

    final line = _CartLine(item, choices);
    final index = _cart.indexWhere(
      (existing) =>
          existing.item.id == item.id &&
          listEquals(existing.optionIds, line.optionIds) &&
          existing.quantity < 50,
    );
    setState(() {
      if (index == -1) {
        _cart.add(line);
      } else {
        _cart[index].quantity++;
      }
    });
  }

  void _proceedToCheckout() {
    if (_cart.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please add items to your cart')),
      );
      return;
    }
    setState(() => _stage = _OrderFlowStage.checkout);
  }

  void _backToBrowsing() {
    setState(() {
      _stage = _OrderFlowStage.browsing;
      _submitError = null;
    });
  }

  Future<bool> _confirmCurrentTruckPosition() async {
    final locations = await widget.apiClient.loadLocations();
    if (!mounted) return false;
    final current = locations
        .where((item) => item.id == _location.id)
        .firstOrNull;
    final position = current?.coordinates;
    if (current == null || !current.canAcceptOrders || position == null) {
      setState(() {
        _submitError =
            '${_location.name} is currently unavailable for pickup. '
            'Go back to choose another location.';
      });
      return false;
    }

    final previous = _location.coordinates;
    if (position.latitude == previous?.latitude &&
        position.longitude == previous?.longitude) {
      return true;
    }

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Pickup location changed'),
        content: Text(
          '${current.name} is open at '
          '${position.latitude.toStringAsFixed(4)}, '
          '${position.longitude.toStringAsFixed(4)}.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Back to checkout'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Use updated location'),
          ),
        ],
      ),
    );
    if (!mounted || confirmed != true) return false;
    setState(() => _location = current);
    return true;
  }

  Future<void> _submitOrder({
    required String fulfillmentMethod,
    String? deliveryAddress,
    double? deliveryLatitude,
    double? deliveryLongitude,
    DateTime? requestedFulfillmentAt,
    String? notificationEmail,
    String? notificationPhone,
  }) async {
    if (_cart.isEmpty || _isSubmitting) return;

    setState(() {
      _isSubmitting = true;
      _submitError = null;
    });

    try {
      if (_location.type == RestaurantLocationType.foodTruck &&
          !await _confirmCurrentTruckPosition()) {
        if (mounted) setState(() => _isSubmitting = false);
        return;
      }
      if (!mounted) return;
      final items = [for (final line in _cart) line.toJson()];
      final idempotencyKey =
          'checkout-${DateTime.now().microsecondsSinceEpoch}';

      final hostedPaymentData = await widget.apiClient.submitOrder(
        locationId: _location.id,
        fulfillmentMethod: fulfillmentMethod,
        items: items,
        idempotencyKey: idempotencyKey,
        deliveryAddress: deliveryAddress,
        deliveryLatitude: deliveryLatitude,
        deliveryLongitude: deliveryLongitude,
        requestedFulfillmentAt: requestedFulfillmentAt,
        notificationEmail: notificationEmail,
        notificationPhone: notificationPhone,
      );

      if (!mounted) return;

      // Establish tracking access using the private token issued with the order.
      final trackingToken =
          hostedPaymentData.trackingAccessToken ??
          hostedPaymentData.redirectUri?.queryParameters['token'] ??
          '';
      final access = await widget.apiClient.requestPrivateOrderAccess(
        orderId: hostedPaymentData.orderId,
        trackingAccessToken: trackingToken,
      );

      if (!mounted) return;

      if (access == null) {
        setState(() {
          _submitError =
              'Your order was created, but tracking access could not be '
              'established. Please contact the restaurant.';
          _isSubmitting = false;
        });
        return;
      }

      setState(() {
        _orderAccess = access;
        _hostedPayment = hostedPaymentData;
        _isSubmitting = false;
        _stage = hostedPaymentData.state == HostedPaymentState.paid
            ? _OrderFlowStage.tracking
            : _OrderFlowStage.paymentProcessing;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _submitError = _customerFacingCheckoutError(e);
        _isSubmitting = false;
      });
    }
  }

  void _transitionToTracking() {
    if (_orderAccess == null) return;
    setState(() => _stage = _OrderFlowStage.tracking);
  }

  @override
  Widget build(BuildContext context) {
    return switch (_stage) {
      _OrderFlowStage.browsing => _MenuBrowsingStage(
        location: _location,
        menu: widget.menu,
        cart: _cart,
        onAddItem: _addToCart,
        onCheckout: _proceedToCheckout,
        onDineIn: widget.location.type == RestaurantLocationType.restaurant
            ? () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => DineInCustomerFlow(
                    locationId: widget.location.id,
                    locationName: widget.location.name,
                    menu: widget.menu,
                    apiClient: widget.diningApiClient,
                  ),
                ),
              )
            : null,
        onBack: widget.onBackToLocations,
      ),
      _OrderFlowStage.checkout => _CheckoutStage(
        location: _location,
        cart: _cart,
        onBack: _backToBrowsing,
        onRemove: (line) => setState(() {
          _cart.remove(line);
          if (_cart.isEmpty) _stage = _OrderFlowStage.browsing;
        }),
        onSubmitOrder: _submitOrder,
        isSubmitting: _isSubmitting,
        submitError: _submitError,
      ),
      _OrderFlowStage.paymentProcessing => _PaymentProcessingStage(
        apiClient: widget.apiClient,
        accountApi: widget.accountApi,
        orderAccess: _orderAccess!,
        initialPayment: _hostedPayment!,
        onComplete: _transitionToTracking,
      ),
      _OrderFlowStage.tracking => _OrderTrackingStage(
        apiClient: widget.apiClient,
        orderAccess: _orderAccess!,
        onComplete: widget.onBackToLocations,
      ),
    };
  }
}

String _customerFacingCheckoutError(Object error) {
  if (error is! ApiHttpException) return error.toString();
  final details = error.details;
  if (details is Map) {
    final detail = details['detail'];
    if (detail is Map) {
      final message = detail['message'];
      final alternatives = detail['alternatives'];
      final alternativeNames = alternatives is List
          ? alternatives
                .whereType<Map>()
                .map((item) => item['locationName'])
                .whereType<String>()
                .toSet()
                .toList()
          : const <String>[];
      if (message is String) {
        return alternativeNames.isEmpty
            ? message
            : '$message Available alternative: ${alternativeNames.join(', ')}.';
      }
    }
  }
  return error.message;
}

enum _OrderFlowStage { browsing, checkout, paymentProcessing, tracking }

class _CartLine {
  _CartLine(this.item, this.choices)
    : optionIds = [for (final choice in choices) choice.id];

  final CustomerMenuItem item;
  final List<MenuOptionChoice> choices;
  final List<String> optionIds;
  int quantity = 1;

  MenuMoney get total => MenuMoney(
    amountMinor: item.priceWithChoices(choices).amountMinor * quantity,
    currency: item.price.currency,
  );

  Map<String, Object?> toJson() => {
    'menuItemId': item.id,
    'quantity': quantity,
    'unitPriceMinor': item.price.amountMinor,
    'optionIds': optionIds,
  };
}

/// Menu browsing and cart management stage.
class _MenuBrowsingStage extends StatefulWidget {
  const _MenuBrowsingStage({
    required this.location,
    required this.menu,
    required this.cart,
    required this.onAddItem,
    required this.onCheckout,
    this.onDineIn,
    required this.onBack,
  });

  final RestaurantLocation location;
  final List<CustomerMenuItem> menu;
  final List<_CartLine> cart;
  final ValueChanged<CustomerMenuItem> onAddItem;
  final VoidCallback onCheckout;
  final VoidCallback? onDineIn;
  final VoidCallback onBack;

  @override
  State<_MenuBrowsingStage> createState() => _MenuBrowsingStageState();
}

class _MenuBrowsingStageState extends State<_MenuBrowsingStage> {
  @override
  Widget build(BuildContext context) {
    final cartTotal = widget.cart.fold(
      0,
      (total, line) => total + line.quantity,
    );

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.location.name),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: widget.onBack,
        ),
        actions: [
          if (widget.onDineIn != null)
            TextButton.icon(
              onPressed: widget.onDineIn,
              icon: const Icon(Icons.table_restaurant_outlined),
              label: const Text('Dine in'),
            ),
          const SizedBox(width: 8),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1000),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text('Menu', style: Theme.of(context).textTheme.headlineSmall),
                const SizedBox(height: 16),
                if (widget.menu.isEmpty)
                  const Text('No items available')
                else
                  GridView.builder(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                          maxCrossAxisExtent: 420,
                          mainAxisSpacing: 16,
                          crossAxisSpacing: 16,
                        ),
                    itemCount: widget.menu.length,
                    itemBuilder: (context, index) {
                      final item = widget.menu[index];
                      return Card(
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Expanded(
                                child: Container(
                                  color: Colors.grey[300],
                                  child: const Center(
                                    child: Icon(Icons.restaurant),
                                  ),
                                ),
                              ),
                              const SizedBox(height: 8),
                              Text(
                                item.name,
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                              if (item.description != null) ...[
                                const SizedBox(height: 4),
                                Text(
                                  item.description!,
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                              const SizedBox(height: 8),
                              Text(
                                item.price.formatted,
                                style: Theme.of(context).textTheme.bodyMedium
                                    ?.copyWith(fontWeight: FontWeight.bold),
                              ),
                              const SizedBox(height: 8),
                              FilledButton(
                                onPressed: item.available
                                    ? () => widget.onAddItem(item)
                                    : null,
                                child: Text(
                                  !item.available
                                      ? 'Unavailable'
                                      : item.options.isEmpty
                                      ? 'Add to Cart'
                                      : 'Customize',
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
              ],
            ),
          ),
        ),
      ),
      bottomNavigationBar: cartTotal > 0
          ? BottomAppBar(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: FilledButton(
                  onPressed: widget.onCheckout,
                  child: Text('Checkout ($cartTotal items)'),
                ),
              ),
            )
          : null,
    );
  }
}

/// Checkout stage: fulfillment method selection and order submission.
class _CheckoutStage extends StatefulWidget {
  const _CheckoutStage({
    required this.location,
    required this.cart,
    required this.onBack,
    required this.onRemove,
    required this.onSubmitOrder,
    required this.isSubmitting,
    required this.submitError,
  });

  final RestaurantLocation location;
  final List<_CartLine> cart;
  final VoidCallback onBack;
  final ValueChanged<_CartLine> onRemove;
  final Future<void> Function({
    required String fulfillmentMethod,
    String? deliveryAddress,
    double? deliveryLatitude,
    double? deliveryLongitude,
    DateTime? requestedFulfillmentAt,
    String? notificationEmail,
    String? notificationPhone,
  })
  onSubmitOrder;
  final bool isSubmitting;
  final String? submitError;

  @override
  State<_CheckoutStage> createState() => _CheckoutStageState();
}

class _CheckoutStageState extends State<_CheckoutStage> {
  String _fulfillmentMethod = 'pickup';
  final _deliveryAddressController = TextEditingController();
  final _deliveryLatitudeController = TextEditingController();
  final _deliveryLongitudeController = TextEditingController();
  final _notificationEmailController = TextEditingController();
  final _notificationPhoneController = TextEditingController();
  late final List<DateTime> _scheduleSlots;
  DateTime? _requestedFulfillmentAt;
  bool _scheduleEnabled = false;
  final Set<String> _notificationChannels = {};
  String? _validationMessage;

  @override
  void initState() {
    super.initState();
    final now = DateTime.now();
    final firstSlot = DateTime(
      now.year,
      now.month,
      now.day,
      now.hour,
      ((now.minute ~/ 15) + 2) * 15,
    );
    _scheduleSlots = List.generate(
      16,
      (index) => firstSlot.add(Duration(minutes: index * 15)),
    );
  }

  @override
  void dispose() {
    _deliveryAddressController.dispose();
    _deliveryLatitudeController.dispose();
    _deliveryLongitudeController.dispose();
    _notificationEmailController.dispose();
    _notificationPhoneController.dispose();
    super.dispose();
  }

  void _submitOrder() {
    double? latitude;
    double? longitude;
    if (_fulfillmentMethod == 'delivery') {
      final address = _deliveryAddressController.text.trim();
      latitude = double.tryParse(_deliveryLatitudeController.text.trim());
      longitude = double.tryParse(_deliveryLongitudeController.text.trim());
      if (address.isEmpty || latitude == null || longitude == null) {
        setState(() {
          _validationMessage =
              'Enter the delivery address, latitude, and longitude so the '
              'delivery area can be checked.';
        });
        return;
      }
      if (latitude < -90 ||
          latitude > 90 ||
          longitude < -180 ||
          longitude > 180) {
        setState(
          () => _validationMessage = 'Enter valid delivery coordinates.',
        );
        return;
      }
    }
    final email = _notificationChannels.contains('email')
        ? _notificationEmailController.text.trim()
        : null;
    final phone = _notificationChannels.contains('text')
        ? _notificationPhoneController.text.replaceAll(RegExp(r'[ ()-]'), '')
        : null;
    if (email != null &&
        !RegExp(r'^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$').hasMatch(email)) {
      setState(
        () => _validationMessage = 'Enter an email address for order updates.',
      );
      return;
    }
    if (phone != null && !RegExp(r'^\+[1-9][0-9]{7,14}$').hasMatch(phone)) {
      setState(
        () => _validationMessage = 'Enter a phone number with country code.',
      );
      return;
    }
    setState(() => _validationMessage = null);
    widget.onSubmitOrder(
      fulfillmentMethod: _fulfillmentMethod,
      deliveryAddress: _fulfillmentMethod == 'delivery'
          ? _deliveryAddressController.text.trim()
          : null,
      deliveryLatitude: latitude,
      deliveryLongitude: longitude,
      requestedFulfillmentAt: _requestedFulfillmentAt,
      notificationEmail: email,
      notificationPhone: phone,
    );
  }

  @override
  Widget build(BuildContext context) {
    final cartTotal = widget.cart.fold(
      0,
      (total, line) => total + line.quantity,
    );
    final subtotalMinor = widget.cart.fold(
      0,
      (total, line) => total + line.total.amountMinor,
    );
    final currency = widget.cart.first.item.price.currency;
    final subtotal = MenuMoney(
      amountMinor: subtotalMinor,
      currency: currency,
    ).formatted;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Checkout'),
        leading: widget.isSubmitting
            ? null
            : IconButton(
                icon: const Icon(Icons.arrow_back),
                onPressed: widget.onBack,
              ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Order Summary',
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: 16),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        for (final line in widget.cart)
                          ListTile(
                            title: Text('${line.quantity}× ${line.item.name}'),
                            subtitle: Text(
                              [
                                if (line.choices.isNotEmpty)
                                  line.choices
                                      .map((choice) => choice.name)
                                      .join(', '),
                                line.total.formatted,
                              ].join('\n'),
                            ),
                            trailing: IconButton(
                              tooltip: 'Remove ${line.item.name}',
                              onPressed: widget.isSubmitting
                                  ? null
                                  : () => widget.onRemove(line),
                              icon: const Icon(Icons.delete_outline),
                            ),
                          ),
                        const Divider(),
                        Text('$cartTotal items'),
                        const SizedBox(height: 8),
                        _TotalRow(label: 'Subtotal', value: subtotal),
                        const _TotalRow(label: 'Discounts', value: r'$0.00'),
                        const _TotalRow(label: 'Tax', value: r'$0.00'),
                        const _TotalRow(label: 'Fees', value: r'$0.00'),
                        const Divider(),
                        _TotalRow(
                          label: 'Amount due before payment',
                          value: subtotal,
                          emphasized: true,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Text(
                  'Fulfillment Method',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 12),
                SegmentedButton<String>(
                  segments: const <ButtonSegment<String>>[
                    ButtonSegment<String>(
                      value: 'pickup',
                      label: Text('Pickup'),
                    ),
                    ButtonSegment<String>(
                      value: 'delivery',
                      label: Text('Delivery'),
                    ),
                  ],
                  selected: <String>{_fulfillmentMethod},
                  onSelectionChanged: widget.isSubmitting
                      ? null
                      : (Set<String> newSelection) {
                          setState(
                            () => _fulfillmentMethod = newSelection.first,
                          );
                        },
                ),
                if (_fulfillmentMethod == 'delivery') ...[
                  const SizedBox(height: 12),
                  TextField(
                    controller: _deliveryAddressController,
                    enabled: !widget.isSubmitting,
                    decoration: const InputDecoration(
                      labelText: 'Delivery Address',
                      hintText: 'Enter your delivery address',
                      border: OutlineInputBorder(),
                    ),
                    maxLines: 2,
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          key: const Key('delivery-latitude'),
                          controller: _deliveryLatitudeController,
                          enabled: !widget.isSubmitting,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                            signed: true,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Latitude',
                            border: OutlineInputBorder(),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextField(
                          key: const Key('delivery-longitude'),
                          controller: _deliveryLongitudeController,
                          enabled: !widget.isSubmitting,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                            signed: true,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Longitude',
                            border: OutlineInputBorder(),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Coordinates are used only to confirm that this address '
                    'is inside the location’s delivery area.',
                  ),
                ],
                const SizedBox(height: 20),
                Text(
                  'Fulfillment time',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                SwitchListTile(
                  value: _scheduleEnabled,
                  onChanged: widget.isSubmitting
                      ? null
                      : (enabled) => setState(() {
                          _scheduleEnabled = enabled;
                          _requestedFulfillmentAt = enabled
                              ? _scheduleSlots.first
                              : null;
                        }),
                  title: Text(
                    _scheduleEnabled
                        ? 'Scheduled fulfillment'
                        : 'As soon as possible',
                  ),
                ),
                if (_scheduleEnabled)
                  DropdownButtonFormField<DateTime>(
                    key: const Key('scheduled-time'),
                    initialValue: _requestedFulfillmentAt,
                    decoration: const InputDecoration(
                      labelText: 'Requested scheduled time',
                      border: OutlineInputBorder(),
                      helperText:
                          'The server confirms location hours and capacity.',
                    ),
                    items: [
                      for (final slot in _scheduleSlots)
                        DropdownMenuItem(
                          value: slot,
                          child: Text(_formatScheduleSlot(slot)),
                        ),
                    ],
                    onChanged: widget.isSubmitting
                        ? null
                        : (value) =>
                              setState(() => _requestedFulfillmentAt = value),
                  ),
                const SizedBox(height: 20),
                Text(
                  'Optional order updates',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const Text('The private web tracker is always available.'),
                CheckboxListTile(
                  value: _notificationChannels.contains('email'),
                  onChanged: widget.isSubmitting
                      ? null
                      : (selected) => setState(() {
                          selected == true
                              ? _notificationChannels.add('email')
                              : _notificationChannels.remove('email');
                        }),
                  title: const Text('Email updates'),
                  controlAffinity: ListTileControlAffinity.leading,
                ),
                if (_notificationChannels.contains('email'))
                  TextField(
                    key: const Key('order-notification-email'),
                    controller: _notificationEmailController,
                    enabled: !widget.isSubmitting,
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    decoration: const InputDecoration(
                      labelText: 'Email address',
                    ),
                  ),
                CheckboxListTile(
                  value: _notificationChannels.contains('text'),
                  onChanged: widget.isSubmitting
                      ? null
                      : (selected) => setState(() {
                          selected == true
                              ? _notificationChannels.add('text')
                              : _notificationChannels.remove('text');
                        }),
                  title: const Text('Text updates'),
                  controlAffinity: ListTileControlAffinity.leading,
                ),
                if (_notificationChannels.contains('text'))
                  TextField(
                    key: const Key('order-notification-phone'),
                    controller: _notificationPhoneController,
                    enabled: !widget.isSubmitting,
                    keyboardType: TextInputType.phone,
                    autofillHints: const [AutofillHints.telephoneNumber],
                    decoration: const InputDecoration(
                      labelText: 'Phone with country code',
                    ),
                  ),
                if (_notificationChannels.isNotEmpty)
                  const Text(
                    'After payment, open the confirmation link sent to each selected contact.',
                  ),
                if (_validationMessage != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    _validationMessage!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ],
                if (widget.submitError != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Theme.of(context).colorScheme.errorContainer,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      'Error: ${widget.submitError}',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ),
                ],
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: widget.isSubmitting ? null : _submitOrder,
                  child: widget.isSubmitting
                      ? const SizedBox(
                          height: 20,
                          width: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Place Order'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  String _formatScheduleSlot(DateTime value) {
    final hour = value.hour % 12 == 0 ? 12 : value.hour % 12;
    final minute = value.minute.toString().padLeft(2, '0');
    final period = value.hour < 12 ? 'AM' : 'PM';
    return '${value.month}/${value.day} at $hour:$minute $period';
  }
}

class _TotalRow extends StatelessWidget {
  const _TotalRow({
    required this.label,
    required this.value,
    this.emphasized = false,
  });

  final String label;
  final String value;
  final bool emphasized;

  @override
  Widget build(BuildContext context) {
    final style = emphasized ? Theme.of(context).textTheme.titleMedium : null;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        children: [
          Expanded(child: Text(label, style: style)),
          Text(value, style: style),
        ],
      ),
    );
  }
}

/// Provider-hosted payment handoff and server-authoritative outcome recovery.
class _PaymentProcessingStage extends StatefulWidget {
  const _PaymentProcessingStage({
    required this.apiClient,
    required this.accountApi,
    required this.orderAccess,
    required this.initialPayment,
    required this.onComplete,
  });

  final CustomerApiClient apiClient;
  final CustomerAccountApi? accountApi;
  final PrivateOrderAccess orderAccess;
  final HostedPaymentViewData initialPayment;
  final VoidCallback onComplete;

  @override
  State<_PaymentProcessingStage> createState() =>
      _PaymentProcessingStageState();
}

class _PaymentProcessingStageState extends State<_PaymentProcessingStage> {
  late HostedPaymentViewData _payment;
  RewardAdjustedOrderSummary? _rewardSummary;
  bool _isChecking = false;
  bool _isApplyingReward = false;

  @override
  void initState() {
    super.initState();
    _payment = widget.initialPayment;
  }

  Future<void> _openHostedCheckout(Uri uri) async {
    if (!uri.hasScheme ||
        !uri.hasAuthority ||
        (uri.scheme != 'https' && uri.scheme != 'http')) {
      _showMessage('The payment provider returned an invalid checkout link.');
      return;
    }

    try {
      final opened = await launchUrl(uri, mode: LaunchMode.externalApplication);
      if (!mounted) return;
      if (!opened) {
        _showMessage('Could not open secure checkout. Please try again.');
        return;
      }
      _showMessage(
        'Complete payment with the provider, return here, then check the order status.',
      );
    } catch (e) {
      if (mounted) _showMessage('Could not open secure checkout: $e');
    }
  }

  Future<void> _checkPaymentOutcome({bool simulate = false}) async {
    if (_isChecking) return;
    setState(() => _isChecking = true);
    try {
      final payment = simulate
          ? await widget.apiClient.completeTestPayment(widget.orderAccess)
          : await widget.apiClient.fetchPaymentOutcome(
              orderId: widget.orderAccess.orderId,
              trackingAccessToken: widget.orderAccess.trackingAccessToken,
            );
      if (!mounted) return;
      setState(() {
        _payment = HostedPaymentViewData(
          orderId: payment.orderId,
          state: payment.state,
          redirectUri: payment.redirectUri ?? _payment.redirectUri,
          localTestCheckout: payment.localTestCheckout,
          detail: payment.detail,
          trackingAccessToken: widget.orderAccess.trackingAccessToken,
        );
        _isChecking = false;
      });
      if (payment.state != HostedPaymentState.paid) {
        _showMessage(
          'Payment is not confirmed yet. No duplicate charge was started.',
        );
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _isChecking = false);
      _showMessage(
        'The payment result could not be confirmed. Check again before retrying: $e',
      );
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _applyReward() async {
    final api = widget.accountApi;
    if (api == null || _isApplyingReward) return;
    setState(() => _isApplyingReward = true);
    try {
      final rewards = await api.loadRewards();
      if (!mounted) return;
      final eligible = rewards.offers.where((offer) => offer.eligible).toList();
      if (eligible.isEmpty) {
        _showMessage('No eligible rewards are available for this order.');
        return;
      }
      final selected = await showDialog<RewardOffer>(
        context: context,
        builder: (context) => SimpleDialog(
          title: const Text('Apply a reward'),
          children: [
            for (final offer in eligible)
              SimpleDialogOption(
                key: Key('checkout-reward-${offer.id}'),
                onPressed: () => Navigator.pop(context, offer),
                child: ListTile(
                  title: Text(offer.name),
                  subtitle: Text(offer.description),
                ),
              ),
          ],
        ),
      );
      if (selected == null) return;
      final summary = await api.applyReward(
        orderId: widget.orderAccess.orderId,
        rewardId: selected.id,
      );
      if (!mounted) return;
      setState(() => _rewardSummary = summary);
      _showMessage('Reward applied. The server-confirmed total is updated.');
    } on Object catch (error) {
      if (mounted) _showMessage('Reward could not be applied: $error');
    } finally {
      if (mounted) setState(() => _isApplyingReward = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        PaymentOutcomeScreen(
          payment: _payment,
          rewardSummary: _rewardSummary,
          onApplyReward:
              widget.accountApi != null &&
                  _payment.redirectUri == null &&
                  _payment.state == HostedPaymentState.requiresAction
              ? _applyReward
              : null,
          onOpenHostedCheckout: _openHostedCheckout,
          onCompleteTestPayment: _isChecking
              ? null
              : () => _checkPaymentOutcome(simulate: true),
          onCheckOrderStatus: _isChecking ? null : () => _checkPaymentOutcome(),
          onRetryPayment: _payment.redirectUri == null
              ? null
              : () => _openHostedCheckout(_payment.redirectUri!),
          onTrackOrder: _payment.state == HostedPaymentState.paid
              ? widget.onComplete
              : null,
        ),
        if (_isChecking || _isApplyingReward)
          const Positioned.fill(
            child: ColoredBox(
              color: Color(0x55000000),
              child: Center(child: CircularProgressIndicator()),
            ),
          ),
      ],
    );
  }
}

/// Order tracking stage: displays real-time order status.
class _OrderTrackingStage extends StatefulWidget {
  const _OrderTrackingStage({
    required this.apiClient,
    required this.orderAccess,
    required this.onComplete,
  });

  final CustomerApiClient apiClient;
  final PrivateOrderAccess orderAccess;
  final VoidCallback onComplete;

  @override
  State<_OrderTrackingStage> createState() => _OrderTrackingStageState();
}

class _OrderTrackingStageState extends State<_OrderTrackingStage> {
  OrderTrackingViewData? _order;
  String? _error;
  String? _refreshError;
  bool _isLoading = true;
  bool _isRefreshing = false;
  LiveConnectionState _liveConnectionState = LiveConnectionState.disconnected;
  StreamSubscription<ApiEvent>? _liveEventSubscription;
  StreamSubscription<LiveConnectionState>? _liveStateSubscription;
  StreamSubscription<Object>? _liveErrorSubscription;
  bool _hasConnected = false;
  bool _liveRefreshInProgress = false;
  bool _liveRefreshQueued = false;

  @override
  void initState() {
    super.initState();
    _loadOrder();
    _startLiveTracking();
  }

  void _startLiveTracking() {
    _liveEventSubscription = widget.apiClient
        .watchOrder(
          widget.orderAccess.orderId,
          trackingAccessToken: widget.orderAccess.trackingAccessToken,
        )
        .listen((_) => _queueLiveRefresh());
    _liveStateSubscription = widget.apiClient.liveConnectionStates.listen((
      state,
    ) {
      if (!mounted) return;
      setState(() => _liveConnectionState = state);
      if (state == LiveConnectionState.connected) {
        if (_hasConnected) _queueLiveRefresh();
        _hasConnected = true;
      }
    });
    _liveErrorSubscription = widget.apiClient.liveErrors.listen((error) {
      if (!mounted) return;
      setState(() {
        _refreshError = error is SubscriptionRejectedException
            ? 'Live order updates are not authorized. Refresh manually.'
            : 'Live updates disconnected. The app will reconnect automatically.';
      });
    });
  }

  void _queueLiveRefresh() {
    if (_liveRefreshInProgress) {
      _liveRefreshQueued = true;
      return;
    }
    unawaited(_refreshFromLive());
  }

  Future<void> _refreshFromLive() async {
    _liveRefreshInProgress = true;
    do {
      _liveRefreshQueued = false;
      try {
        final order = await widget.apiClient.fetchOrder(
          orderId: widget.orderAccess.orderId,
          trackingAccessToken: widget.orderAccess.trackingAccessToken,
        );
        if (!mounted) return;
        setState(() {
          _order = order;
          _refreshError = null;
        });
      } catch (error) {
        if (!mounted) return;
        setState(() {
          _refreshError =
              'Could not recover the latest order after a live update: $error';
        });
      }
    } while (_liveRefreshQueued && mounted);
    _liveRefreshInProgress = false;
  }

  @override
  void dispose() {
    widget.apiClient.stopWatchingOrder(widget.orderAccess.orderId);
    unawaited(_liveEventSubscription?.cancel());
    unawaited(_liveStateSubscription?.cancel());
    unawaited(_liveErrorSubscription?.cancel());
    super.dispose();
  }

  Future<void> _loadOrder() async {
    setState(() {
      _isLoading = true;
      _error = null;
      _refreshError = null;
    });

    try {
      final order = await widget.apiClient.fetchOrder(
        orderId: widget.orderAccess.orderId,
        trackingAccessToken: widget.orderAccess.trackingAccessToken,
      );
      if (mounted) {
        setState(() {
          _order = order;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _refreshOrder() async {
    setState(() {
      _isRefreshing = true;
      _refreshError = null;
    });
    try {
      final order = await widget.apiClient.fetchOrder(
        orderId: widget.orderAccess.orderId,
        trackingAccessToken: widget.orderAccess.trackingAccessToken,
      );
      if (mounted) {
        setState(() {
          _order = order;
          _isRefreshing = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _refreshError = e.toString();
          _isRefreshing = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final order = _order;
    if (order != null) {
      return PrivateOrderTrackingScreen(
        access: widget.orderAccess,
        order: order,
        onRefresh: _refreshOrder,
        isRefreshing: _isRefreshing,
        refreshError: _refreshError,
        liveConnectionState: _liveConnectionState,
        onExit: widget.onComplete,
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Track order'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: widget.onComplete,
        ),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 900),
              child: _isLoading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                  ? Center(
                      child: Column(
                        children: [
                          const Icon(Icons.error_outline, size: 48),
                          const SizedBox(height: 16),
                          Text('Error: $_error'),
                          const SizedBox(height: 16),
                          FilledButton(
                            onPressed: _loadOrder,
                            child: const Text('Retry'),
                          ),
                        ],
                      ),
                    )
                  : const Center(child: Text('No order data')),
            ),
          ),
        ),
      ),
    );
  }
}

/// Private order tracking route handler (for direct URL access).
class _PrivateOrderTrackingRoute extends StatefulWidget {
  const _PrivateOrderTrackingRoute({
    required this.apiConfig,
    required this.orderId,
    required this.trackingToken,
    required this.liveUpdatesEnabled,
  });

  final ApiConfig apiConfig;
  final String orderId;
  final String trackingToken;
  final bool liveUpdatesEnabled;

  @override
  State<_PrivateOrderTrackingRoute> createState() =>
      _PrivateOrderTrackingRouteState();
}

class _PrivateOrderTrackingRouteState
    extends State<_PrivateOrderTrackingRoute> {
  late RestClient _restClient;
  RecoveringWebSocketClient? _websocketClient;
  late CustomerApiClient _apiClient;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(config: widget.apiConfig);
    if (widget.liveUpdatesEnabled) {
      _websocketClient = RecoveringWebSocketClient(
        config: widget.apiConfig,
        reloadFromRest: (_) async {},
      );
    }
    _apiClient = CustomerApiClient(
      restClient: _restClient,
      websocketClient: _websocketClient,
    );
  }

  @override
  void dispose() {
    if (_websocketClient case final websocket?) {
      unawaited(websocket.dispose());
    }
    _restClient.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final access = PrivateOrderAccess(
      orderId: widget.orderId,
      trackingAccessToken: widget.trackingToken,
    );

    return _OrderTrackingStage(
      apiClient: _apiClient,
      orderAccess: access,
      onComplete: () => Navigator.of(context).pop(),
    );
  }
}
