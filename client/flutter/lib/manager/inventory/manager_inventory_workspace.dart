import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../shared/auth/auth.dart';
import '../../shared/data/data.dart';
import 'inventory_api.dart';
import 'inventory_controller.dart';
import 'inventory_dashboard_screen.dart';
import 'inventory_models.dart';

class ManagerInventoryWorkspace extends StatefulWidget {
  const ManagerInventoryWorkspace({
    required this.apiConfig,
    required this.session,
    this.liveUpdatesEnabled = true,
    super.key,
  });

  final ApiConfig apiConfig;
  final WorkspaceSession session;
  final bool liveUpdatesEnabled;

  @override
  State<ManagerInventoryWorkspace> createState() =>
      _ManagerInventoryWorkspaceState();
}

class _ManagerInventoryWorkspaceState extends State<ManagerInventoryWorkspace> {
  late final RestClient _restClient;
  late final InventoryApi _api;
  late final LiveEventClient _liveClient;
  RecoveringWebSocketClient? _recoveringClient;
  late final InventoryController _controller;

  @override
  void initState() {
    super.initState();
    _restClient = RestClient(
      config: widget.apiConfig,
      accessTokenProvider: () async => widget.session.accessToken,
    );
    _api = InventoryApi(_restClient);
    if (widget.liveUpdatesEnabled) {
      final recovering = RecoveringWebSocketClient(
        config: widget.apiConfig,
        reloadFromRest: (_) async => _controller.refresh(),
      )..setAccessToken(widget.session.accessToken);
      _recoveringClient = recovering;
      _liveClient = recovering;
    } else {
      _liveClient = _DisabledInventoryLiveClient();
    }
    _controller = InventoryController(
      locationId: widget.session.locationId,
      gateway: _api,
      reload: _api.loadInventory,
      liveClient: _liveClient,
    );
    unawaited(_controller.initialize());
  }

  @override
  void dispose() {
    _controller.dispose();
    if (_recoveringClient case final client?) unawaited(client.dispose());
    _restClient.close();
    super.dispose();
  }

  Future<void> _adjust(InventoryBalanceSnapshot balance) async {
    final adjustment = await showDialog<InventoryAdjustmentDraft>(
      context: context,
      builder: (_) => _InventoryAdjustmentDialog(balance: balance),
    );
    if (adjustment == null) return;
    await _controller.adjust(balance.ingredientId, adjustment);
    if (!mounted || _controller.errorMessage != null) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('${balance.ingredientName} inventory updated.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        final balances = _controller.balances;
        final locationName = balances.isEmpty
            ? widget.session.locationId
            : balances.first.locationName;
        return InventoryDashboardScreen(
          locationId: widget.session.locationId,
          locationName: locationName,
          balances: balances,
          onAdjust: _controller.accessDenied ? null : _adjust,
          onRefresh: _controller.accessDenied
              ? null
              : () => unawaited(_controller.refresh()),
          isLoading: _controller.isBusy,
          errorMessage: _controller.errorMessage,
        );
      },
    );
  }
}

class _InventoryAdjustmentDialog extends StatefulWidget {
  const _InventoryAdjustmentDialog({required this.balance});

  final InventoryBalanceSnapshot balance;

  @override
  State<_InventoryAdjustmentDialog> createState() =>
      _InventoryAdjustmentDialogState();
}

class _InventoryAdjustmentDialogState
    extends State<_InventoryAdjustmentDialog> {
  final _formKey = GlobalKey<FormState>();
  final _quantityController = TextEditingController();
  late final TextEditingController _thresholdController;
  InventoryMovementReason _reason = InventoryMovementReason.adjustment;

  @override
  void initState() {
    super.initState();
    _thresholdController = TextEditingController(
      text: widget.balance.lowStockThreshold.toInt().toString(),
    );
  }

  @override
  void dispose() {
    _quantityController.dispose();
    _thresholdController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('Update ${widget.balance.ingredientName}'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('Current stock: ${widget.balance.formattedQuantity}'),
              const SizedBox(height: 14),
              TextFormField(
                key: const Key('inventory-quantity-delta'),
                controller: _quantityController,
                decoration: const InputDecoration(
                  labelText: 'Quantity change (optional)',
                  helperText: 'Use a negative number to reduce stock.',
                  border: OutlineInputBorder(),
                ),
                keyboardType: const TextInputType.numberWithOptions(
                  signed: true,
                ),
                inputFormatters: [
                  FilteringTextInputFormatter.allow(RegExp(r'^-?\d*')),
                ],
                validator: (value) {
                  if (value == null || value.trim().isEmpty) return null;
                  final quantity = int.tryParse(value);
                  if (quantity == null || quantity == 0) {
                    return 'Enter a non-zero whole-number change.';
                  }
                  if (_reason == InventoryMovementReason.receipt &&
                      quantity < 0) {
                    return 'Received stock must be positive.';
                  }
                  if (_reason == InventoryMovementReason.waste &&
                      quantity > 0) {
                    return 'Waste must be negative.';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 14),
              DropdownButtonFormField<InventoryMovementReason>(
                key: const Key('inventory-movement-reason'),
                initialValue: _reason,
                decoration: const InputDecoration(
                  labelText: 'Reason',
                  border: OutlineInputBorder(),
                ),
                items: [
                  for (final reason in InventoryMovementReason.values)
                    DropdownMenuItem(value: reason, child: Text(reason.label)),
                ],
                onChanged: (value) {
                  if (value != null) setState(() => _reason = value);
                },
              ),
              const SizedBox(height: 14),
              TextFormField(
                key: const Key('inventory-low-stock-threshold'),
                controller: _thresholdController,
                decoration: const InputDecoration(
                  labelText: 'Low-stock threshold',
                  border: OutlineInputBorder(),
                ),
                keyboardType: TextInputType.number,
                inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                validator: (value) => int.tryParse(value ?? '') == null
                    ? 'Enter a whole-number threshold.'
                    : null,
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          key: const Key('save-inventory-adjustment'),
          onPressed: _submit,
          child: const Text('Save'),
        ),
      ],
    );
  }

  void _submit() {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    final quantity = int.tryParse(_quantityController.text);
    final threshold = int.parse(_thresholdController.text);
    if (quantity == null && threshold == widget.balance.lowStockThreshold) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Enter an inventory change.')),
      );
      return;
    }
    Navigator.pop(
      context,
      InventoryAdjustmentDraft(
        quantityDelta: quantity?.toDouble(),
        lowStockThreshold: threshold.toDouble(),
        reason: _reason,
      ),
    );
  }
}

final class _DisabledInventoryLiveClient implements LiveEventClient {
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
