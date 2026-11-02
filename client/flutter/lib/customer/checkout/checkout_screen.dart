import 'package:flutter/material.dart';

import 'checkout_models.dart';

class CheckoutScreen extends StatelessWidget {
  const CheckoutScreen({
    required this.checkout,
    required this.onStartHostedPayment,
    this.isSubmitting = false,
    this.onBack,
    super.key,
  });

  final CheckoutViewData checkout;
  final VoidCallback onStartHostedPayment;
  final bool isSubmitting;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Checkout'),
        leading: onBack == null
            ? null
            : IconButton(
                tooltip: 'Back to menu',
                onPressed: onBack,
                icon: const Icon(Icons.arrow_back),
              ),
      ),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final wide = constraints.maxWidth >= 900;
            final content = wide
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        flex: 3,
                        child: _OrderDetails(checkout: checkout),
                      ),
                      const SizedBox(width: 24),
                      Expanded(
                        flex: 2,
                        child: _PaymentSummary(
                          checkout: checkout,
                          isSubmitting: isSubmitting,
                          onStartHostedPayment: onStartHostedPayment,
                        ),
                      ),
                    ],
                  )
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _OrderDetails(checkout: checkout),
                      const SizedBox(height: 20),
                      _PaymentSummary(
                        checkout: checkout,
                        isSubmitting: isSubmitting,
                        onStartHostedPayment: onStartHostedPayment,
                      ),
                    ],
                  );
            return SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 1180),
                  child: content,
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _OrderDetails extends StatelessWidget {
  const _OrderDetails({required this.checkout});

  final CheckoutViewData checkout;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Review your order',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  checkout.locationName,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 6),
                Text(checkout.fulfillmentMethod.label),
                if (checkout.deliveryAddress case final String address
                    when address.trim().isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(address),
                ],
                if (checkout.requestedFulfillmentAt
                    case final DateTime time) ...[
                  const SizedBox(height: 4),
                  Text('Requested for ${_formatDateTime(time)}'),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        for (final line in checkout.lines) ...[
          _CheckoutLineCard(line: line),
          const SizedBox(height: 10),
        ],
      ],
    );
  }

  String _formatDateTime(DateTime value) {
    final local = value.toLocal();
    final minute = local.minute.toString().padLeft(2, '0');
    return '${local.month}/${local.day}/${local.year} '
        '${local.hour}:$minute';
  }
}

class _CheckoutLineCard extends StatelessWidget {
  const _CheckoutLineCard({required this.line});

  final CheckoutLine line;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            CircleAvatar(child: Text('${line.quantity}×')),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    line.name,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  if (line.selectedOptions.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(line.selectedOptions.join(', ')),
                  ],
                  if (line.notes case final String notes
                      when notes.trim().isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text('Note: $notes'),
                  ],
                ],
              ),
            ),
            const SizedBox(width: 12),
            Text(line.lineTotal.formatted),
          ],
        ),
      ),
    );
  }
}

class _PaymentSummary extends StatelessWidget {
  const _PaymentSummary({
    required this.checkout,
    required this.isSubmitting,
    required this.onStartHostedPayment,
  });

  final CheckoutViewData checkout;
  final bool isSubmitting;
  final VoidCallback onStartHostedPayment;

  @override
  Widget build(BuildContext context) {
    final totals = checkout.totals;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Order total', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 14),
            _TotalRow(label: 'Subtotal', value: totals.subtotal.formatted),
            if (totals.discount case final discount?)
              _TotalRow(label: 'Discount', value: '-${discount.formatted}'),
            _TotalRow(label: 'Tax', value: totals.tax.formatted),
            _TotalRow(label: 'Fees', value: totals.fees.formatted),
            const Divider(height: 24),
            _TotalRow(
              label: 'Total',
              value: totals.total.formatted,
              emphasized: true,
            ),
            const SizedBox(height: 14),
            const Text(
              'Prices and availability are confirmed by the restaurant before payment.',
            ),
            const SizedBox(height: 12),
            DecoratedBox(
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.secondaryContainer,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Padding(
                padding: EdgeInsets.all(12),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(Icons.lock_outline, size: 20),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Card details are entered on the payment provider’s secure page. '
                        'This app does not collect or store your full card number.',
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (checkout.validationMessage case final String message) ...[
              const SizedBox(height: 12),
              Text(
                message,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 18),
            FilledButton.icon(
              onPressed: checkout.canStartPayment && !isSubmitting
                  ? onStartHostedPayment
                  : null,
              icon: isSubmitting
                  ? const SizedBox.square(
                      dimension: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.open_in_new),
              label: Text(
                isSubmitting
                    ? 'Preparing checkout…'
                    : 'Continue to secure payment',
              ),
            ),
          ],
        ),
      ),
    );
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
    final style = emphasized
        ? Theme.of(
            context,
          ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)
        : Theme.of(context).textTheme.bodyMedium;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          Expanded(child: Text(label, style: style)),
          Text(value, style: style),
        ],
      ),
    );
  }
}
