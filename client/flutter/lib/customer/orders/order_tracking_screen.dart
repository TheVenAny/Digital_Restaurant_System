import 'package:flutter/material.dart';

import 'order_models.dart';

class PrivateOrderTrackingScreen extends StatelessWidget {
  PrivateOrderTrackingScreen({
    required this.access,
    required this.order,
    this.onRefresh,
    this.isRefreshing = false,
    this.refreshError,
    this.onExit,
    super.key,
  }) : assert(access.orderId == order.id);

  final PrivateOrderAccess access;
  final OrderTrackingViewData order;
  final VoidCallback? onRefresh;
  final bool isRefreshing;
  final String? refreshError;
  final VoidCallback? onExit;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Track order'),
        leading: onExit == null
            ? null
            : IconButton(
                tooltip: 'Close tracker',
                onPressed: onExit,
                icon: const Icon(Icons.close),
              ),
        actions: [
          if (onRefresh != null)
            IconButton(
              tooltip: 'Refresh order status',
              onPressed: isRefreshing ? null : onRefresh,
              icon: isRefreshing
                  ? const SizedBox.square(
                      dimension: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.refresh),
            ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 900),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _PrivacyNotice(orderId: access.orderId),
                  if (refreshError != null) ...[
                    const SizedBox(height: 12),
                    _RefreshError(message: refreshError!),
                  ],
                  const SizedBox(height: 16),
                  _StatusHeader(order: order),
                  const SizedBox(height: 16),
                  LayoutBuilder(
                    builder: (context, constraints) {
                      if (constraints.maxWidth >= 760) {
                        return Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(child: _StatusProgress(order: order)),
                            const SizedBox(width: 16),
                            Expanded(child: _OrderDetails(order: order)),
                          ],
                        );
                      }
                      return Column(
                        children: [
                          _StatusProgress(order: order),
                          const SizedBox(height: 16),
                          _OrderDetails(order: order),
                        ],
                      );
                    },
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _PrivacyNotice extends StatelessWidget {
  const _PrivacyNotice({required this.orderId});

  final String orderId;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          children: [
            const Icon(Icons.lock_outline),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'Private tracker for order $orderId. Keep this tracker link private.',
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _RefreshError extends StatelessWidget {
  const _RefreshError({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.errorContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Text('$message Showing the last confirmed order status.'),
      ),
    );
  }
}

class _StatusHeader extends StatelessWidget {
  const _StatusHeader({required this.order});

  final OrderTrackingViewData order;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              order.status.label,
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 6),
            Text('${order.fulfillmentMethod.label} from ${order.locationName}'),
            if (order.estimatedFulfillmentAt case final DateTime estimate) ...[
              const SizedBox(height: 8),
              Text('Estimated fulfillment: ${_formatDateTime(estimate)}'),
            ],
            const SizedBox(height: 8),
            Text(
              'Last updated ${_formatDateTime(order.updatedAt)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }

  String _formatDateTime(DateTime value) {
    final local = value.toLocal();
    final minute = local.minute.toString().padLeft(2, '0');
    return '${local.month}/${local.day}/${local.year} ${local.hour}:$minute';
  }
}

class _StatusProgress extends StatelessWidget {
  const _StatusProgress({required this.order});

  final OrderTrackingViewData order;

  @override
  Widget build(BuildContext context) {
    if (order.status == CustomerOrderStatus.cancelled) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Row(
            children: [
              Icon(
                Icons.cancel_outlined,
                color: Theme.of(context).colorScheme.error,
              ),
              const SizedBox(width: 10),
              const Expanded(child: Text('This order was cancelled.')),
            ],
          ),
        ),
      );
    }

    final steps = order.fulfillmentMethod == TrackedFulfillmentMethod.delivery
        ? const [
            CustomerOrderStatus.accepted,
            CustomerOrderStatus.preparing,
            CustomerOrderStatus.outForDelivery,
            CustomerOrderStatus.fulfilled,
          ]
        : const [
            CustomerOrderStatus.accepted,
            CustomerOrderStatus.preparing,
            CustomerOrderStatus.readyForPickup,
            CustomerOrderStatus.fulfilled,
          ];
    final currentIndex = steps.indexOf(order.status);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Progress', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            for (var index = 0; index < steps.length; index++)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Row(
                  children: [
                    Icon(
                      currentIndex >= index
                          ? Icons.check_circle
                          : Icons.circle_outlined,
                      color: currentIndex >= index
                          ? Theme.of(context).colorScheme.primary
                          : null,
                    ),
                    const SizedBox(width: 10),
                    Text(steps[index].label),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _OrderDetails extends StatelessWidget {
  const _OrderDetails({required this.order});

  final OrderTrackingViewData order;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Order details',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 12),
            for (final line in order.items)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  children: [
                    Text('${line.quantity}×'),
                    const SizedBox(width: 8),
                    Expanded(child: Text(line.displayName)),
                  ],
                ),
              ),
            const Divider(height: 24),
            Row(
              children: [
                const Expanded(child: Text('Total')),
                Text(
                  order.total.formatted,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            if (order.paymentStatus case final paymentStatus?) ...[
              const SizedBox(height: 8),
              Text('Payment: ${paymentStatus.label}'),
            ],
          ],
        ),
      ),
    );
  }
}
