import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'shared/data/data.dart';
import 'customer/customer.dart';
import 'customer/menu/meal_customization_dialog.dart';

/// Root application shell for customer, staff, and manager experiences.
class RestaurantApp extends StatelessWidget {
  const RestaurantApp({required this.config, super.key});

  final ApiConfig config;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Digital Restaurant System',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF8A3B12)),
        useMaterial3: true,
      ),
      home: PortalHomeScreen(apiConfig: config),
      onGenerateRoute: (settings) => _generateRoute(settings),
    );
  }

  Route<dynamic>? _generateRoute(RouteSettings settings) {
    // Handle private order access URLs like /track/order-id/token
    if (settings.name?.startsWith('/track/') == true) {
      final parts = settings.name!.split('/').where((p) => p.isNotEmpty).toList();
      if (parts.length >= 3) {
        final orderId = parts[1];
        final token = parts[2];
        return MaterialPageRoute(
          builder: (_) => _PrivateOrderTrackingRoute(
            apiConfig: config,
            orderId: orderId,
            trackingToken: token,
          ),
        );
      }
    }
    return null;
  }
}

class PortalHomeScreen extends StatelessWidget {
  const PortalHomeScreen({required this.apiConfig, super.key});

  final ApiConfig apiConfig;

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
        builder: (_) => _WorkspaceScreen(role: role, apiConfig: apiConfig),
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
  });

  final String role;
  final ApiConfig apiConfig;

  @override
  Widget build(BuildContext context) {
    return switch (role) {
      'Customer' => _CustomerWorkspace(apiConfig: apiConfig),
      'Staff' => _StaffWorkspace(apiConfig: apiConfig),
      'Manager' => _ManagerWorkspace(apiConfig: apiConfig),
      _ => _UnknownRoleScreen(role: role),
    };
  }
}

class _CustomerWorkspace extends StatefulWidget {
  const _CustomerWorkspace({required this.apiConfig});

  final ApiConfig apiConfig;

  @override
  State<_CustomerWorkspace> createState() => _CustomerWorkspaceState();
}

class _CustomerWorkspaceState extends State<_CustomerWorkspace> {
  late final RestClient _restClient;
  late final CustomerApiClient _apiClient;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(config: widget.apiConfig);
    _apiClient = CustomerApiClient(restClient: _restClient);
  }

  @override
  void dispose() {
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
      ),
      body: _CustomerContent(apiClient: _apiClient),
    );
  }
}

class _CustomerContent extends StatefulWidget {
  const _CustomerContent({required this.apiClient});

  final CustomerApiClient apiClient;

  @override
  State<_CustomerContent> createState() => _CustomerContentState();
}

class _CustomerContentState extends State<_CustomerContent> {
  List<RestaurantLocation>? _locations;
  Map<String, List<CustomerMenuItem>>? _menusByLocation;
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
      setState(() {
        _locations = locations;
        _isLoading = false;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _loadMenuForLocation(String locationId) async {
    try {
      final menu = await widget.apiClient.loadMenu(locationId);
      setState(() {
        _menusByLocation ??= {};
        _menusByLocation![locationId] = menu;
      });
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to load menu: $e')),
        );
      }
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

    final locations = _locations ?? [];
    if (locations.isEmpty) {
      return const Center(
        child: Text('No locations available'),
      );
    }

    return LocationSelectionScreen(
      locations: locations,
      onLocationSelected: (location) async {
        final menus = _menusByLocation?[location.id];
        if (menus == null) {
          await _loadMenuForLocation(location.id);
        }
        if (mounted) {
          Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) => _CustomerOrderFlow(
                apiClient: widget.apiClient,
                location: location,
                menu: _menusByLocation?[location.id] ?? const [],
                onBackToLocations: () => Navigator.of(context).pop(),
              ),
            ),
          );
        }
      },
    );
  }
}

class _StaffWorkspace extends StatelessWidget {
  const _StaffWorkspace({required this.apiConfig});

  final ApiConfig apiConfig;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Staff'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: const Center(
        child: Text(
          'Staff workspace is being loaded. '
          'Please ensure you are signed in with appropriate staff credentials.',
        ),
      ),
    );
  }
}

class _ManagerWorkspace extends StatelessWidget {
  const _ManagerWorkspace({required this.apiConfig});

  final ApiConfig apiConfig;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Manager'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: const Center(
        child: Text(
          'Manager workspace is being loaded. '
          'Please ensure you are signed in with appropriate manager credentials.',
        ),
      ),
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
    required this.location,
    required this.menu,
    required this.onBackToLocations,
  });

  final CustomerApiClient apiClient;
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

  /// Order access after successful payment.
  PrivateOrderAccess? _orderAccess;

  /// Error from order submission or payment processing.
  String? _submitError;

  /// Whether an order is currently being submitted.
  bool _isSubmitting = false;

  @override
  void initState() {
    super.initState();
    _stage = _OrderFlowStage.browsing;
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

  Future<void> _submitOrder({
    required String fulfillmentMethod,
    String? deliveryAddress,
  }) async {
    if (_cart.isEmpty) return;

    setState(() {
      _isSubmitting = true;
      _submitError = null;
    });

    try {
      final items = [for (final line in _cart) line.toJson()];
      final idempotencyKey = 'checkout-${DateTime.now().microsecondsSinceEpoch}';

      final hostedPaymentData = await widget.apiClient.submitOrder(
        locationId: widget.location.id,
        fulfillmentMethod: fulfillmentMethod,
        items: items,
        idempotencyKey: idempotencyKey,
        deliveryAddress: deliveryAddress,
      );

      if (!mounted) return;

      // Establish tracking access using the private token issued with the order.
      final trackingToken = hostedPaymentData.trackingAccessToken ??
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
        _isSubmitting = false;
        _stage = hostedPaymentData.state == HostedPaymentState.paid
            ? _OrderFlowStage.tracking
            : _OrderFlowStage.paymentProcessing;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _submitError = e.toString();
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
          location: widget.location,
          menu: widget.menu,
          cart: _cart,
          onAddItem: _addToCart,
          onCheckout: _proceedToCheckout,
          onBack: widget.onBackToLocations,
        ),
      _OrderFlowStage.checkout => _CheckoutStage(
          location: widget.location,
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
          orderAccess: _orderAccess!,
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
    required this.onBack,
  });

  final RestaurantLocation location;
  final List<CustomerMenuItem> menu;
  final List<_CartLine> cart;
  final ValueChanged<CustomerMenuItem> onAddItem;
  final VoidCallback onCheckout;
  final VoidCallback onBack;

  @override
  State<_MenuBrowsingStage> createState() => _MenuBrowsingStageState();
}

class _MenuBrowsingStageState extends State<_MenuBrowsingStage> {
  @override
  Widget build(BuildContext context) {
    final cartTotal = widget.cart.fold(0, (total, line) => total + line.quantity);

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.location.name),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: widget.onBack,
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1000),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Menu',
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: 16),
                if (widget.menu.isEmpty)
                  const Text('No items available')
                else
                  GridView.builder(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                      maxCrossAxisExtent: 300,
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
                                  style:
                                      Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                              const SizedBox(height: 8),
                              Text(
                                item.price.formatted,
                                style: Theme.of(context)
                                    .textTheme
                                    .bodyMedium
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
  final Function(
      {required String fulfillmentMethod, String? deliveryAddress})
      onSubmitOrder;
  final bool isSubmitting;
  final String? submitError;

  @override
  State<_CheckoutStage> createState() => _CheckoutStageState();
}

class _CheckoutStageState extends State<_CheckoutStage> {
  String _fulfillmentMethod = 'pickup';
  final _deliveryAddressController = TextEditingController();

  @override
  void dispose() {
    _deliveryAddressController.dispose();
    super.dispose();
  }

  void _submitOrder() {
    widget.onSubmitOrder(
      fulfillmentMethod: _fulfillmentMethod,
      deliveryAddress: _fulfillmentMethod == 'delivery'
          ? _deliveryAddressController.text
          : null,
    );
  }

  @override
  Widget build(BuildContext context) {
    final cartTotal = widget.cart.fold(0, (total, line) => total + line.quantity);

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
                            subtitle: Text([
                              if (line.choices.isNotEmpty)
                                line.choices.map((choice) => choice.name).join(', '),
                              line.total.formatted,
                            ].join('\n')),
                            trailing: IconButton(
                              tooltip: 'Remove ${line.item.name}',
                              onPressed: widget.isSubmitting
                                  ? null
                                  : () => widget.onRemove(line),
                              icon: const Icon(Icons.delete_outline),
                            ),
                          ),
                        const Divider(),
                        Text(
                          'Total: $cartTotal items',
                          style: Theme.of(context).textTheme.titleMedium,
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
                              () => _fulfillmentMethod = newSelection.first);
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
}

/// Payment processing stage: simulates the hosted payment and completes it
/// through the backend's simulated gateway before moving to order tracking.
class _PaymentProcessingStage extends StatefulWidget {
  const _PaymentProcessingStage({
    required this.apiClient,
    required this.orderAccess,
    required this.onComplete,
  });

  final CustomerApiClient apiClient;
  final PrivateOrderAccess orderAccess;
  final VoidCallback onComplete;

  @override
  State<_PaymentProcessingStage> createState() =>
      _PaymentProcessingStageState();
}

class _PaymentProcessingStageState extends State<_PaymentProcessingStage> {
  bool _isProcessing = true;
  bool _isPaid = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _processPayment();
  }

  Future<void> _processPayment() async {
    setState(() {
      _isProcessing = true;
      _isPaid = false;
      _error = null;
    });

    try {
      // Simulate the hosted payment provider taking a moment to process.
      await Future<void>.delayed(const Duration(seconds: 2));
      if (!mounted) return;

      final order = await widget.apiClient.completeSimulatedPayment(
        orderId: widget.orderAccess.orderId,
        trackingAccessToken: widget.orderAccess.trackingAccessToken,
      );
      if (!mounted) return;

      if (order.paymentStatus == CustomerPaymentStatus.paid) {
        setState(() {
          _isProcessing = false;
          _isPaid = true;
        });
        // Briefly show the confirmation before moving to tracking.
        await Future<void>.delayed(const Duration(milliseconds: 1200));
        if (!mounted) return;
        widget.onComplete();
      } else {
        setState(() {
          _isProcessing = false;
          _error = 'Payment was not completed. Please try again.';
        });
      }
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _error = e.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Processing Payment'),
        automaticallyImplyLeading: false,
      ),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (_isProcessing) ...[
                const CircularProgressIndicator(),
                const SizedBox(height: 20),
                Text('Order: ${widget.orderAccess.orderId}'),
                const SizedBox(height: 12),
                const Text('Processing your payment...'),
                const SizedBox(height: 8),
                Text(
                  'Please wait while we confirm your payment.',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ] else if (_isPaid) ...[
                const Icon(Icons.check_circle, color: Colors.green, size: 64),
                const SizedBox(height: 20),
                Text('Order: ${widget.orderAccess.orderId}'),
                const SizedBox(height: 12),
                const Text('Payment approved!'),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: widget.onComplete,
                  child: const Text('Track Your Order'),
                ),
              ] else ...[
                const Icon(Icons.error_outline, color: Colors.red, size: 64),
                const SizedBox(height: 20),
                Text('Order: ${widget.orderAccess.orderId}'),
                const SizedBox(height: 12),
                const Text('Payment failed'),
                const SizedBox(height: 8),
                Text(
                  _error ?? 'Something went wrong.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _processPayment,
                  child: const Text('Retry Payment'),
                ),
              ],
            ],
          ),
        ),
      ),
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

  @override
  void initState() {
    super.initState();
    _loadOrder();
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
  });

  final ApiConfig apiConfig;
  final String orderId;
  final String trackingToken;

  @override
  State<_PrivateOrderTrackingRoute> createState() =>
      _PrivateOrderTrackingRouteState();
}

class _PrivateOrderTrackingRouteState extends State<_PrivateOrderTrackingRoute> {
  late RestClient _restClient;
  late CustomerApiClient _apiClient;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(config: widget.apiConfig);
    _apiClient = CustomerApiClient(restClient: _restClient);
  }

  @override
  void dispose() {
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
