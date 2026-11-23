import 'dart:async';

import 'package:flutter/material.dart';

import '../shared/auth/auth.dart';
import '../shared/data/data.dart';
import 'integration/integration.dart';
import 'inventory/inventory.dart';
import 'operations/operations.dart';

class ManagerWorkspaceEntry extends StatelessWidget {
  const ManagerWorkspaceEntry({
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
      role: WorkspaceRole.manager,
      authenticator: authenticator,
      workspaceBuilder: (context, session, signOut) => Scaffold(
        appBar: AppBar(
          title: const Text('Manager workspace'),
          actions: [
            IconButton(
              key: const Key('manager-sign-out'),
              tooltip: 'Sign out',
              onPressed: signOut,
              icon: const Icon(Icons.logout),
            ),
          ],
        ),
        body: _ManagerAccessSummary(
          session: session,
          apiConfig: apiConfig,
          liveUpdatesEnabled: liveUpdatesEnabled,
        ),
      ),
    );
  }
}

class _ManagerAccessSummary extends StatelessWidget {
  const _ManagerAccessSummary({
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
          'Authorized manager access',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 12),
        ListTile(
          leading: const Icon(Icons.store_outlined),
          title: const Text('Assigned location'),
          subtitle: Text(session.locationId),
        ),
        ListTile(
          leading: const Icon(Icons.manage_accounts_outlined),
          title: const Text('Manager account'),
          subtitle: Text(session.subject),
        ),
        const Divider(),
        _toolTile(
          context,
          icon: Icons.settings_outlined,
          title: 'Location operations',
          subtitle: 'Hours, service modes, availability, and capacity',
          tool: _ManagerTool.operations,
        ),
        _toolTile(
          context,
          icon: Icons.local_shipping_outlined,
          title: 'Food-truck position',
          subtitle: 'Update coordinates and current service availability',
          tool: _ManagerTool.truckPosition,
        ),
        _toolTile(
          context,
          icon: Icons.restaurant_menu_outlined,
          title: 'Menu and pricing',
          subtitle: 'Maintain prices and location-specific availability',
          tool: _ManagerTool.menu,
        ),
        _toolTile(
          context,
          icon: Icons.inventory_2_outlined,
          title: 'Inventory and low-stock alerts',
          subtitle: 'View and adjust stock only at the assigned location',
          tool: _ManagerTool.inventory,
        ),
        _toolTile(
          context,
          icon: Icons.admin_panel_settings_outlined,
          title: 'Staff grants and revocation',
          subtitle: 'Manage access only for the assigned location',
          tool: _ManagerTool.staffAccess,
        ),
      ],
    );
  }

  Widget _toolTile(
    BuildContext context, {
    required IconData icon,
    required String title,
    required String subtitle,
    required _ManagerTool tool,
  }) {
    return ListTile(
      leading: Icon(icon),
      title: Text(title),
      subtitle: Text(subtitle),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => _ManagerToolRoute(
            session: session,
            apiConfig: apiConfig,
            liveUpdatesEnabled: liveUpdatesEnabled,
            tool: tool,
          ),
        ),
      ),
    );
  }
}

enum _ManagerTool { operations, truckPosition, menu, inventory, staffAccess }

class _ManagerToolRoute extends StatefulWidget {
  const _ManagerToolRoute({
    required this.session,
    required this.apiConfig,
    required this.liveUpdatesEnabled,
    required this.tool,
  });

  final WorkspaceSession session;
  final ApiConfig apiConfig;
  final bool liveUpdatesEnabled;
  final _ManagerTool tool;

  @override
  State<_ManagerToolRoute> createState() => _ManagerToolRouteState();
}

class _ManagerToolRouteState extends State<_ManagerToolRoute> {
  late final RestClient _restClient;
  late final ManagerManagementApi _api;
  RecoveringWebSocketClient? _recoveringClient;
  late final LiveEventClient _liveClient;
  Future<LocationOperationsSnapshot>? _operationsFuture;
  ManagerOperationsController? _controller;
  bool _controllerInitialized = false;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(
      config: widget.apiConfig,
      accessTokenProvider: () async => widget.session.accessToken,
    );
    _api = ManagerManagementApi(_restClient);
    if (widget.liveUpdatesEnabled) {
      final recovering = RecoveringWebSocketClient(
        config: widget.apiConfig,
        reloadFromRest: (_) async {
          await _controller?.refreshLiveLocation();
        },
      )..setAccessToken(widget.session.accessToken);
      _recoveringClient = recovering;
      _liveClient = recovering;
    } else {
      _liveClient = _DisabledManagerLiveClient();
    }
    if (widget.tool == _ManagerTool.operations ||
        widget.tool == _ManagerTool.truckPosition) {
      _operationsFuture = _api.loadOperations(widget.session.locationId);
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    if (_recoveringClient case final client?) unawaited(client.dispose());
    _restClient.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return switch (widget.tool) {
      _ManagerTool.operations ||
      _ManagerTool.truckPosition => _buildOperationsTool(),
      _ManagerTool.menu => _ManagerMenuRoute(
        api: _api,
        locationId: widget.session.locationId,
      ),
      _ManagerTool.inventory => ManagerInventoryWorkspace(
        apiConfig: widget.apiConfig,
        session: widget.session,
        liveUpdatesEnabled: widget.liveUpdatesEnabled,
      ),
      _ManagerTool.staffAccess => _ManagerStaffAccessRoute(
        api: _api,
        locationId: widget.session.locationId,
      ),
    };
  }

  Widget _buildOperationsTool() {
    return FutureBuilder<LocationOperationsSnapshot>(
      future: _operationsFuture,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return _ManagerLoadError(
            message: '${snapshot.error}',
            onRetry: () => setState(
              () => _operationsFuture = _api.loadOperations(
                widget.session.locationId,
              ),
            ),
          );
        }
        if (!snapshot.hasData) {
          return const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          );
        }
        final controller = _controller ??= ManagerOperationsController(
          gateway: _api,
          liveClient: _liveClient,
          initialOperations: snapshot.data!,
        );
        if (!_controllerInitialized) {
          _controllerInitialized = true;
          unawaited(controller.initialize());
        }
        return AnimatedBuilder(
          animation: controller,
          builder: (context, _) {
            if (controller.accessDenied || controller.operations == null) {
              return _ManagerLoadError(
                message:
                    controller.errorMessage ?? 'Location access was denied.',
              );
            }
            if (widget.tool == _ManagerTool.operations) {
              return LocationOperationsScreen(
                operations: controller.operations!,
                onSave: controller.saveOperations,
                isSaving: controller.isSaving,
                errorMessage: controller.errorMessage,
              );
            }
            if (controller.operations!.locationType !=
                ManagedLocationType.foodTruck) {
              return const _ManagerLoadError(
                message:
                    'Truck-position updates are available only for food-truck locations.',
              );
            }
            final position = controller.truckPosition;
            if (position == null) {
              return const Scaffold(
                body: Center(child: CircularProgressIndicator()),
              );
            }
            return TruckPositionScreen(
              position: position,
              onSave: controller.saveTruckPosition,
              onUseDevicePosition: () => ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text(
                    'Enter coordinates manually when device location is unavailable.',
                  ),
                ),
              ),
              isSaving: controller.isSaving,
              errorMessage: controller.errorMessage,
            );
          },
        );
      },
    );
  }
}

class _ManagerMenuRoute extends StatefulWidget {
  const _ManagerMenuRoute({required this.api, required this.locationId});

  final ManagerManagementApi api;
  final String locationId;

  @override
  State<_ManagerMenuRoute> createState() => _ManagerMenuRouteState();
}

class _ManagerMenuRouteState extends State<_ManagerMenuRoute> {
  List<ManagedMenuItem>? _items;
  String? _error;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  Future<void> _load() async {
    try {
      final items = await widget.api.loadMenu(widget.locationId);
      if (mounted) setState(() => _items = items);
    } on Object catch (error) {
      if (mounted) setState(() => _error = '$error');
    }
  }

  Future<void> _save(List<ManagedMenuItem> items) async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final saved = await widget.api.saveMenu(widget.locationId, items);
      if (!mounted) return;
      setState(() => _items = saved);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Menu changes saved.')));
    } on Object catch (error) {
      if (mounted) setState(() => _error = '$error');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    if (items == null && _error != null) {
      return _ManagerLoadError(message: _error!, onRetry: _load);
    }
    if (items == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return MenuManagementScreen(
      locationName: widget.locationId,
      items: items,
      onSave: _save,
      isSaving: _saving,
      errorMessage: _error,
    );
  }
}

class _ManagerStaffAccessRoute extends StatefulWidget {
  const _ManagerStaffAccessRoute({required this.api, required this.locationId});

  final ManagerManagementApi api;
  final String locationId;

  @override
  State<_ManagerStaffAccessRoute> createState() =>
      _ManagerStaffAccessRouteState();
}

class _ManagerStaffAccessRouteState extends State<_ManagerStaffAccessRoute> {
  bool _saving = false;
  String? _error;
  String? _result;

  Future<void> _update({
    required String staffId,
    required String role,
    required bool granted,
  }) async {
    setState(() {
      _saving = true;
      _error = null;
      _result = null;
    });
    try {
      final assignments = await widget.api.updateStaffAccess(
        staffId: staffId,
        locationId: widget.locationId,
        role: role,
        granted: granted,
      );
      if (!mounted) return;
      final active = assignments.any(
        (assignment) =>
            assignment.locationId == widget.locationId && assignment.active,
      );
      setState(() {
        _result = active
            ? 'Access granted for $staffId at ${widget.locationId}.'
            : 'Access revoked for $staffId at ${widget.locationId}.';
      });
    } on Object catch (error) {
      if (mounted) setState(() => _error = '$error');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return StaffAccessScreen(
      locationId: widget.locationId,
      onUpdateAccess: _update,
      isSaving: _saving,
      errorMessage: _error,
      resultMessage: _result,
    );
  }
}

class _ManagerLoadError extends StatelessWidget {
  const _ManagerLoadError({required this.message, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Manager workspace')),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.lock_outline, size: 48),
              const SizedBox(height: 12),
              Text(message, textAlign: TextAlign.center),
              if (onRetry != null) ...[
                const SizedBox(height: 16),
                FilledButton(onPressed: onRetry, child: const Text('Retry')),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

final class _DisabledManagerLiveClient implements LiveEventClient {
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
