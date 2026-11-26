import 'package:flutter/material.dart';

import 'checkout_models.dart';
import '../account/account_models.dart';

class PaymentOutcomeScreen extends StatelessWidget {
  const PaymentOutcomeScreen({
    required this.payment,
    this.onOpenHostedCheckout,
    this.onCompleteTestPayment,
    this.onCheckOrderStatus,
    this.onRetryPayment,
    this.onTrackOrder,
    this.onApplyReward,
    this.rewardSummary,
    super.key,
  });

  final HostedPaymentViewData payment;
  final ValueChanged<Uri>? onOpenHostedCheckout;
  final VoidCallback? onCompleteTestPayment;
  final VoidCallback? onCheckOrderStatus;
  final VoidCallback? onRetryPayment;
  final VoidCallback? onTrackOrder;
  final VoidCallback? onApplyReward;
  final RewardAdjustedOrderSummary? rewardSummary;

  @override
  Widget build(BuildContext context) {
    final presentation = _presentationFor(payment.state);
    return Scaffold(
      appBar: AppBar(title: const Text('Payment status')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 620),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(presentation.icon, size: 56),
                      const SizedBox(height: 16),
                      Text(
                        payment.localTestCheckout
                            ? 'Test checkout'
                            : presentation.title,
                        style: Theme.of(context).textTheme.headlineSmall,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 10),
                      Text(
                        payment.localTestCheckout
                            ? 'Complete a simulated payment. No card is needed.'
                            : payment.detail ?? presentation.message,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'Order ${payment.orderId}',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                      if (rewardSummary case final summary?) ...[
                        const SizedBox(height: 16),
                        const Divider(),
                        _RewardTotalRow(
                          label: 'Subtotal',
                          value: summary.subtotal.formatted,
                        ),
                        _RewardTotalRow(
                          label: 'Reward discount',
                          value: '-${summary.rewardDiscount.formatted}',
                        ),
                        _RewardTotalRow(
                          label: 'Updated total',
                          value: summary.total.formatted,
                          emphasized: true,
                        ),
                      ],
                      const SizedBox(height: 20),
                      if (onApplyReward != null) ...[
                        OutlinedButton.icon(
                          key: const Key('apply-checkout-reward'),
                          onPressed: onApplyReward,
                          icon: const Icon(Icons.card_giftcard_outlined),
                          label: const Text('Apply account reward'),
                        ),
                        const SizedBox(height: 10),
                      ],
                      ..._buildActions(),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  List<Widget> _buildActions() {
    switch (payment.state) {
      case HostedPaymentState.requiresAction:
        if (payment.localTestCheckout) {
          return [
            FilledButton(
              onPressed: onCompleteTestPayment,
              child: const Text('Complete test payment'),
            ),
          ];
        }
        final redirect = payment.redirectUri;
        return [
          FilledButton.icon(
            onPressed: redirect != null && onOpenHostedCheckout != null
                ? () => onOpenHostedCheckout!(redirect)
                : null,
            icon: const Icon(Icons.open_in_new),
            label: const Text('Open secure payment'),
          ),
          if (onCheckOrderStatus != null) ...[
            const SizedBox(height: 8),
            TextButton(
              onPressed: onCheckOrderStatus,
              child: const Text('I completed payment — check status'),
            ),
          ],
        ];
      case HostedPaymentState.verifying:
      case HostedPaymentState.unknown:
        return [
          const Text(
            'Do not submit another payment while the result is uncertain.',
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: onCheckOrderStatus,
            child: const Text('Check order status'),
          ),
        ];
      case HostedPaymentState.paid:
        return [
          FilledButton(
            onPressed: onTrackOrder,
            child: const Text('Track order'),
          ),
        ];
      case HostedPaymentState.failed:
      case HostedPaymentState.cancelled:
        return [
          FilledButton(
            onPressed: onRetryPayment,
            child: const Text('Try payment again'),
          ),
          if (onCheckOrderStatus != null) ...[
            const SizedBox(height: 8),
            TextButton(
              onPressed: onCheckOrderStatus,
              child: const Text('Check order status'),
            ),
          ],
        ];
    }
  }

  _PaymentPresentation _presentationFor(HostedPaymentState state) {
    return switch (state) {
      HostedPaymentState.requiresAction => const _PaymentPresentation(
        icon: Icons.lock_outline,
        title: 'Secure payment is ready',
        message: 'Continue on the payment provider’s hosted checkout page.',
      ),
      HostedPaymentState.verifying => const _PaymentPresentation(
        icon: Icons.hourglass_top,
        title: 'Confirming payment',
        message: 'The provider has not confirmed the final result yet.',
      ),
      HostedPaymentState.paid => const _PaymentPresentation(
        icon: Icons.check_circle_outline,
        title: 'Payment confirmed',
        message: 'Your order has been paid and can now be tracked.',
      ),
      HostedPaymentState.failed => const _PaymentPresentation(
        icon: Icons.error_outline,
        title: 'Payment was not completed',
        message: 'No confirmed payment was received. You can try again.',
      ),
      HostedPaymentState.cancelled => const _PaymentPresentation(
        icon: Icons.cancel_outlined,
        title: 'Payment was cancelled',
        message: 'Your order was not paid. You can return to secure checkout.',
      ),
      HostedPaymentState.unknown => const _PaymentPresentation(
        icon: Icons.help_outline,
        title: 'Payment result is uncertain',
        message: 'We could not confirm whether the payment completed.',
      ),
    };
  }
}

class _RewardTotalRow extends StatelessWidget {
  const _RewardTotalRow({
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

final class _PaymentPresentation {
  const _PaymentPresentation({
    required this.icon,
    required this.title,
    required this.message,
  });

  final IconData icon;
  final String title;
  final String message;
}
