import 'package:flutter/material.dart';

import '../menu/menu_models.dart';
import 'dining_models.dart';
import 'table_access_notice.dart';

class TableBillScreen extends StatefulWidget {
  const TableBillScreen({
    required this.session,
    required this.bill,
    required this.onStartCheckout,
    this.onBack,
    this.isSubmitting = false,
    this.checkoutError,
    super.key,
  });

  final DiningTableSession session;
  final DiningBill bill;
  final ValueChanged<MenuMoney> onStartCheckout;
  final VoidCallback? onBack;
  final bool isSubmitting;
  final String? checkoutError;

  @override
  State<TableBillScreen> createState() => _TableBillScreenState();
}

class _TableBillScreenState extends State<TableBillScreen> {
  static const _tipOptions = [0, 15, 20, 25];
  int _selectedTipPercent = 0;

  @override
  Widget build(BuildContext context) {
    final tip = widget.bill.tipForPercent(_selectedTipPercent);
    final total = widget.bill.totalWithTip(tip);
    final enabled =
        widget.session.canUseDigitalService &&
        !widget.bill.settled &&
        !widget.isSubmitting;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Table bill'),
        leading: widget.onBack == null
            ? null
            : IconButton(
                tooltip: 'Back to dine-in menu',
                onPressed: widget.onBack,
                icon: const Icon(Icons.arrow_back),
              ),
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 760),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    '${widget.session.locationName} • ${widget.session.tableLabel}',
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  if (!widget.session.canUseDigitalService) ...[
                    const SizedBox(height: 14),
                    TableAccessNotice(session: widget.session),
                  ],
                  const SizedBox(height: 16),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(18),
                      child: Column(
                        children: [
                          for (final line in widget.bill.lines)
                            Padding(
                              padding: const EdgeInsets.symmetric(vertical: 5),
                              child: Row(
                                children: [
                                  Text('${line.quantity}×'),
                                  const SizedBox(width: 8),
                                  Expanded(child: Text(line.name)),
                                  Text(line.lineTotal.formatted),
                                ],
                              ),
                            ),
                          const Divider(height: 24),
                          _BillRow(
                            label: 'Subtotal',
                            value: widget.bill.subtotal.formatted,
                          ),
                          _BillRow(
                            label: 'Tax',
                            value: widget.bill.tax.formatted,
                          ),
                          _BillRow(
                            label: 'Amount before tip',
                            value: widget.bill.amountDueBeforeTip.formatted,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 14),
                  Text(
                    'Optional tip',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (final percent in _tipOptions)
                        ChoiceChip(
                          label: Text(percent == 0 ? 'No tip' : '$percent%'),
                          selected: _selectedTipPercent == percent,
                          onSelected: enabled
                              ? (_) => setState(
                                  () => _selectedTipPercent = percent,
                                )
                              : null,
                        ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(18),
                      child: Column(
                        children: [
                          _BillRow(label: 'Tip', value: tip.formatted),
                          const Divider(height: 20),
                          _BillRow(
                            label: 'Total',
                            value: total.formatted,
                            emphasized: true,
                          ),
                        ],
                      ),
                    ),
                  ),
                  if (widget.bill.settled) ...[
                    const SizedBox(height: 12),
                    const Text(
                      'This bill is already settled.',
                      textAlign: TextAlign.center,
                    ),
                  ],
                  if (widget.checkoutError case final error?) ...[
                    const SizedBox(height: 12),
                    Text(
                      error,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ],
                  const SizedBox(height: 16),
                  const _HostedPaymentNotice(),
                  const SizedBox(height: 16),
                  FilledButton.icon(
                    onPressed: enabled
                        ? () => widget.onStartCheckout(tip)
                        : null,
                    icon: widget.isSubmitting
                        ? const SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.lock_outline),
                    label: Text(
                      widget.isSubmitting
                          ? 'Preparing payment…'
                          : 'Continue to secure payment',
                    ),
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

class _BillRow extends StatelessWidget {
  const _BillRow({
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
        : null;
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

class _HostedPaymentNotice extends StatelessWidget {
  const _HostedPaymentNotice();

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(10),
      ),
      child: const Padding(
        padding: EdgeInsets.all(12),
        child: Text(
          'Payment details are entered on the provider’s secure page. '
          'The bill is settled only after payment is confirmed.',
        ),
      ),
    );
  }
}
