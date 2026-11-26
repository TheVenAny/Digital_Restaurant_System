import 'package:flutter/material.dart';

import 'staff_order_models.dart';

class StaffOrderQueueScreen extends StatelessWidget {
  const StaffOrderQueueScreen({
    required this.locationName,
    required this.orders,
    required this.onOpenOrder,
    required this.onRefresh,
    required this.onRecordOrder,
    this.isLoading = false,
    this.errorMessage,
    super.key,
  });

  final String locationName;
  final List<StaffQueueOrder> orders;
  final ValueChanged<StaffQueueOrder> onOpenOrder;
  final VoidCallback onRefresh;
  final VoidCallback onRecordOrder;
  final bool isLoading;
  final String? errorMessage;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('$locationName order queue'),
        actions: [
          IconButton(
            tooltip: 'Refresh order queue',
            onPressed: isLoading ? null : onRefresh,
            icon: const Icon(Icons.refresh),
          ),
          const SizedBox(width: 8),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: onRecordOrder,
        icon: const Icon(Icons.add),
        label: const Text('Record order'),
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (isLoading) const LinearProgressIndicator(),
            if (errorMessage case final message?)
              _QueueError(message: message, onRetry: onRefresh),
            Expanded(
              child: orders.isEmpty && !isLoading && errorMessage == null
                  ? const _EmptyQueue()
                  : RefreshIndicator(
                      onRefresh: () async => onRefresh(),
                      child: ListView.separated(
                        padding: const EdgeInsets.fromLTRB(20, 20, 20, 100),
                        itemCount: orders.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 12),
                        itemBuilder: (context, index) {
                          final order = orders[index];
                          return _QueueOrderCard(
                            order: order,
                            onOpen: () => onOpenOrder(order),
                          );
                        },
                      ),
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

class _QueueError extends StatelessWidget {
  const _QueueError({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return MaterialBanner(
      content: Text(message),
      leading: const Icon(Icons.lock_outline),
      actions: [TextButton(onPressed: onRetry, child: const Text('Retry'))],
    );
  }
}

class _EmptyQueue extends StatelessWidget {
  const _EmptyQueue();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Padding(
        padding: EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.task_alt, size: 48),
            SizedBox(height: 12),
            Text('No active orders for this location.'),
          ],
        ),
      ),
    );
  }
}

class _QueueOrderCard extends StatelessWidget {
  const _QueueOrderCard({required this.order, required this.onOpen});

  final StaffQueueOrder order;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    final estimate = order.estimatedFulfillmentAt;
    return Card(
      child: InkWell(
        onTap: onOpen,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Order ${order.shortId}',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                  ),
                  Chip(label: Text(order.status.label)),
                ],
              ),
              Text(order.fulfillmentMethod.label),
              if (order.tableLabel case final table?) Text(table),
              const SizedBox(height: 10),
              Text(
                order.lines
                    .map((line) => '${line.quantity}× ${line.name}')
                    .join(' • '),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  const Icon(Icons.schedule, size: 18),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      estimate == null
                          ? 'No fulfillment estimate'
                          : 'Estimated ${_formatDateTime(estimate)}',
                    ),
                  ),
                  Text(
                    order.total.formatted,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  String _formatDateTime(DateTime value) {
    final local = value.toLocal();
    final minute = local.minute.toString().padLeft(2, '0');
    return '${local.month}/${local.day} ${local.hour}:$minute';
  }
}
