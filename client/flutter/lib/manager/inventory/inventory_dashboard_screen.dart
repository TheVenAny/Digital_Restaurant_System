import 'package:flutter/material.dart';

import 'inventory_models.dart';

class InventoryDashboardScreen extends StatefulWidget {
  const InventoryDashboardScreen({
    required this.locationId,
    required this.locationName,
    required this.balances,
    this.onAdjust,
    this.onRefresh,
    this.isLoading = false,
    this.errorMessage,
    super.key,
  });

  final String locationId;
  final String locationName;
  final List<InventoryBalanceSnapshot> balances;
  final ValueChanged<InventoryBalanceSnapshot>? onAdjust;
  final VoidCallback? onRefresh;
  final bool isLoading;
  final String? errorMessage;

  @override
  State<InventoryDashboardScreen> createState() =>
      _InventoryDashboardScreenState();
}

class _InventoryDashboardScreenState extends State<InventoryDashboardScreen> {
  bool _lowStockOnly = false;

  @override
  Widget build(BuildContext context) {
    final locationBalances = widget.balances
        .where((balance) => balance.locationId == widget.locationId)
        .toList(growable: false);
    final lowStockCount = locationBalances
        .where((balance) => balance.isLowStock)
        .length;
    final visibleBalances = _lowStockOnly
        ? locationBalances.where((balance) => balance.isLowStock).toList()
        : locationBalances;

    return Scaffold(
      appBar: AppBar(
        title: Text('${widget.locationName} inventory'),
        actions: [
          if (widget.onRefresh != null)
            IconButton(
              tooltip: 'Refresh inventory',
              onPressed: widget.isLoading ? null : widget.onRefresh,
              icon: const Icon(Icons.refresh),
            ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1000),
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                Text(
                  'Stock at ${widget.locationName}',
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: 6),
                const Text(
                  'Quantities and alerts shown here apply only to this location.',
                ),
                const SizedBox(height: 16),
                _LowStockSummary(count: lowStockCount),
                const SizedBox(height: 12),
                SwitchListTile(
                  key: const Key('low-stock-only'),
                  title: const Text('Show low stock only'),
                  value: _lowStockOnly,
                  onChanged: (value) => setState(() => _lowStockOnly = value),
                ),
                if (widget.errorMessage case final message?) ...[
                  const SizedBox(height: 8),
                  Text(
                    message,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ],
                if (widget.isLoading) ...[
                  const SizedBox(height: 12),
                  const LinearProgressIndicator(),
                ],
                const SizedBox(height: 12),
                if (visibleBalances.isEmpty)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Text(
                        _lowStockOnly
                            ? 'No low-stock ingredients at this location.'
                            : 'No inventory has been recorded for this location.',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  )
                else
                  for (final balance in visibleBalances)
                    _InventoryBalanceCard(
                      balance: balance,
                      onAdjust: widget.onAdjust == null
                          ? null
                          : () => widget.onAdjust!(balance),
                    ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _LowStockSummary extends StatelessWidget {
  const _LowStockSummary({required this.count});

  final int count;

  @override
  Widget build(BuildContext context) {
    final warning = count > 0;
    return Card(
      color: warning
          ? Theme.of(context).colorScheme.errorContainer
          : Theme.of(context).colorScheme.secondaryContainer,
      child: ListTile(
        leading: Icon(warning ? Icons.warning_amber : Icons.check_circle),
        title: Text(
          warning
              ? '$count low-stock ${count == 1 ? 'ingredient' : 'ingredients'}'
              : 'All tracked ingredients are above threshold',
        ),
      ),
    );
  }
}

class _InventoryBalanceCard extends StatelessWidget {
  const _InventoryBalanceCard({required this.balance, this.onAdjust});

  final InventoryBalanceSnapshot balance;
  final VoidCallback? onAdjust;

  @override
  Widget build(BuildContext context) {
    final status = balance.isOutOfStock
        ? 'Out of stock'
        : balance.isLowStock
        ? 'Low stock'
        : 'In stock';
    return Card(
      key: Key('inventory-${balance.ingredientId}'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            Icon(
              balance.isLowStock ? Icons.inventory_2_outlined : Icons.inventory,
              color: balance.isLowStock
                  ? Theme.of(context).colorScheme.error
                  : Theme.of(context).colorScheme.primary,
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    balance.ingredientName,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  Text('${balance.formattedQuantity} · $status'),
                  Text(
                    'Low-stock threshold: ${balance.formattedThreshold}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
            ),
            if (onAdjust != null)
              OutlinedButton(
                onPressed: onAdjust,
                child: const Text('Record change'),
              ),
          ],
        ),
      ),
    );
  }
}
