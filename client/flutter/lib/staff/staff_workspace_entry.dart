import 'dart:async';

import 'package:flutter/material.dart';

import '../customer/customer.dart';
import '../customer/menu/meal_customization_dialog.dart';
import '../shared/auth/auth.dart';
import '../shared/data/data.dart';
import 'integration/staff_operations_controller.dart';
import 'orders/orders.dart';
import 'service/service.dart';

class StaffWorkspaceEntry extends StatelessWidget {
  const StaffWorkspaceEntry({
    required this.apiConfig,
    required this.authenticator,
    this.liveUpdatesEnabled = true,
    super.key,
  });

  final ApiConfig apiConfig;
  final WorkspaceAuthenticator authenticator;
  final bool liveUpdatesEnabled;

  @override
  Widget build(BuildContext context) {
    return OperationalWorkspaceEntry(
      role: WorkspaceRole.staff,
      authenticator: authenticator,
      workspaceBuilder: (context, session, signOut) => Scaffold(
        appBar: AppBar(
          title: const Text('Staff workspace'),
          actions: [
            IconButton(
              key: const Key('staff-sign-out'),
              tooltip: 'Sign out',
              onPressed: signOut,
              icon: const Icon(Icons.logout),
            ),
          ],
        ),
        body: _StaffAccessSummary(
          session: session,
          apiConfig: apiConfig,
          liveUpdatesEnabled: liveUpdatesEnabled,
        ),
      ),
    );
  }
}

class _StaffAccessSummary extends StatelessWidget {
  const _StaffAccessSummary({
    required this.session,
    required this.apiConfig,
    required this.liveUpdatesEnabled,
  });

  final WorkspaceSession session;
  final ApiConfig apiConfig;
  final bool liveUpdatesEnabled;

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text(
          'Authorized staff access',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 12),
        ListTile(
          leading: const Icon(Icons.store_outlined),
          title: const Text('Assigned location'),
          subtitle: Text(session.locationId),
        ),
        ListTile(
          leading: const Icon(Icons.badge_outlined),
          title: const Text('Staff account'),
          subtitle: Text(session.subject),
        ),
        const Divider(),
        ListTile(
          leading: Icon(Icons.receipt_long_outlined),
          title: Text('Order queue and kitchen updates'),
          subtitle: Text(
            'Protected API requests will recheck this location grant.',
          ),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => _open(context, _StaffTool.orders),
        ),
        ListTile(
          leading: Icon(Icons.room_service_outlined),
          title: Text('Table service requests'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => _open(context, _StaffTool.service),
        ),
        ListTile(
          leading: Icon(Icons.add_shopping_cart_outlined),
          title: Text('Phone and in-person order entry'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => _open(context, _StaffTool.recordOrder),
        ),
      ],
    );
  }

  void _open(BuildContext context, _StaffTool tool) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => _StaffOperationalWorkspace(
          session: session,
          apiConfig: apiConfig,
          liveUpdatesEnabled: liveUpdatesEnabled,
          initialTool: tool,
        ),
      ),
    );
  }
}

enum _StaffTool { orders, service, recordOrder }

class _StaffOperationalWorkspace extends StatefulWidget {
  const _StaffOperationalWorkspace({
    required this.session,
    required this.apiConfig,
    required this.liveUpdatesEnabled,
    required this.initialTool,
  });

  final WorkspaceSession session;
  final ApiConfig apiConfig;
  final bool liveUpdatesEnabled;
  final _StaffTool initialTool;

  @override
  State<_StaffOperationalWorkspace> createState() =>
      _StaffOperationalWorkspaceState();
}

class _StaffOperationalWorkspaceState
    extends State<_StaffOperationalWorkspace> {
  late final RestClient _restClient;
  late final LiveEventClient _liveClient;
  RecoveringWebSocketClient? _recoveringClient;
  late final StaffOperationsController _controller;
  late final CustomerApiClient _menuApi;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(
      config: widget.apiConfig,
      accessTokenProvider: () async => widget.session.accessToken,
    );
    if (widget.liveUpdatesEnabled) {
      final recovering = RecoveringWebSocketClient(
        config: widget.apiConfig,
        reloadFromRest: (_) async {},
      )..setAccessToken(widget.session.accessToken);
      _recoveringClient = recovering;
      _liveClient = recovering;
    } else {
      _liveClient = _DisabledLiveEventClient();
    }
    _controller = StaffOperationsController(
      gateway: OperationalApi(_restClient),
      liveClient: _liveClient,
      locationId: widget.session.locationId,
    );
    _menuApi = CustomerApiClient(restClient: _restClient);
    unawaited(_controller.initialize());
    WidgetsBinding.instance.addPostFrameCallback((_) => _openInitialTool());
  }

  void _openInitialTool() {
    if (!mounted) return;
    switch (widget.initialTool) {
      case _StaffTool.orders:
        _openQueue();
      case _StaffTool.service:
        _openService();
      case _StaffTool.recordOrder:
        _openRecordOrder();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    if (_recoveringClient case final client?) unawaited(client.dispose());
    _restClient.close();
    super.dispose();
  }

  void _openQueue() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => StaffOrderQueueScreen(
            locationName: widget.session.locationId,
            orders: _controller.orders,
            onOpenOrder: _openOrder,
            onRefresh: _controller.refreshQueue,
            onRecordOrder: _openRecordOrder,
            isLoading: _controller.isLoading,
            errorMessage: _controller.errorMessage,
          ),
        ),
      ),
    );
  }

  void _openService() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => TableServiceDashboard(
            locationName: widget.session.locationId,
            assignments: const [],
            requests: _controller.serviceRequests,
            onUpdateRequest: _controller.updateServiceRequest,
            onRefresh: _controller.refreshServiceRequests,
            isLoading: _controller.isLoading,
            errorMessage: _controller.errorMessage,
          ),
        ),
      ),
    );
  }

  void _openOrder(StaffQueueOrder order) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => KitchenOrderUpdateScreen(
            order: _controller.orders.firstWhere(
              (candidate) => candidate.id == order.id,
              orElse: () => order,
            ),
            isSubmitting: _controller.isLoading,
            errorMessage: _controller.errorMessage,
            onSubmitUpdate: (draft) async {
              await _controller.updateOrderStatus(order.id, draft);
              if (context.mounted && _controller.errorMessage == null) {
                Navigator.of(context).pop();
              }
            },
          ),
        ),
      ),
    );
  }

  void _openRecordOrder() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => _StaffOrderEntryRoute(
          session: widget.session,
          controller: _controller,
          menuApi: _menuApi,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return const Scaffold(body: Center(child: CircularProgressIndicator()));
  }
}

class _StaffOrderEntryRoute extends StatefulWidget {
  const _StaffOrderEntryRoute({
    required this.session,
    required this.controller,
    required this.menuApi,
  });

  final WorkspaceSession session;
  final StaffOperationsController controller;
  final CustomerApiClient menuApi;

  @override
  State<_StaffOrderEntryRoute> createState() => _StaffOrderEntryRouteState();
}

class _StaffOrderEntryRouteState extends State<_StaffOrderEntryRoute> {
  final List<StaffOrderLine> _lines = [];
  List<CustomerMenuItem>? _menu;

  Future<void> _addItem() async {
    try {
      final menu =
          _menu ?? await widget.menuApi.loadMenu(widget.session.locationId);
      _menu = menu;
      if (!mounted) return;
      final item = await showDialog<CustomerMenuItem>(
        context: context,
        builder: (context) => SimpleDialog(
          title: const Text('Choose a menu item'),
          children: [
            for (final item in menu.where((item) => item.available))
              SimpleDialogOption(
                onPressed: () => Navigator.pop(context, item),
                child: ListTile(
                  title: Text(item.name),
                  trailing: Text(item.price.formatted),
                ),
              ),
          ],
        ),
      );
      if (!mounted || item == null) return;
      final choices = item.options.isEmpty
          ? const <MenuOptionChoice>[]
          : await showDialog<List<MenuOptionChoice>>(
              context: context,
              builder: (_) => MealCustomizationDialog(item: item),
            );
      if (!mounted || choices == null) return;
      setState(() {
        _lines.add(
          StaffOrderLine(
            menuItemId: item.id,
            name: item.name,
            quantity: 1,
            optionIds: [for (final choice in choices) choice.id],
            optionLabels: [for (final choice in choices) choice.name],
            lineTotal: item.priceWithChoices(choices),
          ),
        );
      });
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Menu could not be loaded: $error')),
        );
      }
    }
  }

  Future<void> _submit(StaffEnteredOrderDraft draft) async {
    await widget.controller.recordOrder(draft);
    if (!mounted || widget.controller.errorMessage != null) return;
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) => StaffOrderEntryScreen(
        locationId: widget.session.locationId,
        locationName: widget.session.locationId,
        lines: _lines,
        onAddItem: _addItem,
        onRemoveItem: (index) => setState(() => _lines.removeAt(index)),
        onSubmitOrder: _submit,
        isSubmitting: widget.controller.isLoading,
        errorMessage: widget.controller.errorMessage,
      ),
    );
  }
}

final class _DisabledLiveEventClient implements LiveEventClient {
  @override
  Stream<ApiEvent> get events => const Stream.empty();

  @override
  Stream<Object> get errors => const Stream.empty();

  @override
  Future<void> connect() async {}

  @override
  void subscribe(ApiResource resource, {String? afterEventId}) {}

  @override
  void unsubscribe(ApiResource resource) {}
}
