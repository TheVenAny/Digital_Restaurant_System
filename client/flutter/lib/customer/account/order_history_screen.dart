import 'package:flutter/material.dart';

import 'account_models.dart';

class OrderHistoryScreen extends StatelessWidget {
  const OrderHistoryScreen({
    required this.orders,
    this.onSelectOrder,
    this.isLoading = false,
    this.errorMessage,
    super.key,
  });

  final List<AccountOrderSummary> orders;
  final ValueChanged<AccountOrderSummary>? onSelectOrder;
  final bool isLoading;
  final String? errorMessage;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Order history')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            if (isLoading) const LinearProgressIndicator(),
            if (errorMessage case final message?) ...[
              Text(
                message,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
              const SizedBox(height: 12),
            ],
            if (orders.isEmpty && !isLoading)
              const Card(
                child: Padding(
                  padding: EdgeInsets.all(24),
                  child: Text(
                    'No past orders yet. Guest orders are not automatically added to account history.',
                    textAlign: TextAlign.center,
                  ),
                ),
              )
            else
              for (final order in orders)
                Card(
                  key: Key('history-${order.id}'),
                  child: ListTile(
                    title: Text(order.locationName),
                    subtitle: Text(
                      '${_formatDate(order.placedAt)} · ${order.statusLabel}\n${order.itemNames.join(', ')}',
                    ),
                    isThreeLine: order.itemNames.isNotEmpty,
                    trailing: Text(order.total.formatted),
                    onTap: onSelectOrder == null
                        ? null
                        : () => onSelectOrder!(order),
                  ),
                ),
          ],
        ),
      ),
    );
  }

  String _formatDate(DateTime value) {
    final local = value.toLocal();
    return '${local.month}/${local.day}/${local.year}';
  }
}
