import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'staff_order_models.dart';

class KitchenOrderUpdateScreen extends StatefulWidget {
  const KitchenOrderUpdateScreen({
    required this.order,
    required this.onSubmitUpdate,
    this.isSubmitting = false,
    this.errorMessage,
    this.now = DateTime.now,
    super.key,
  });

  final StaffQueueOrder order;
  final ValueChanged<StaffStatusUpdateDraft> onSubmitUpdate;
  final bool isSubmitting;
  final String? errorMessage;
  final DateTime Function() now;

  @override
  State<KitchenOrderUpdateScreen> createState() =>
      _KitchenOrderUpdateScreenState();
}

class _KitchenOrderUpdateScreenState extends State<KitchenOrderUpdateScreen> {
  final _formKey = GlobalKey<FormState>();
  final _estimateController = TextEditingController();
  StaffOrderStatus? _selectedStatus;

  List<StaffOrderStatus> get _allowedStatuses =>
      widget.order.status.nextStatusesFor(widget.order.fulfillmentMethod);

  @override
  void initState() {
    super.initState();
    _selectedStatus = _allowedStatuses.firstOrNull;
    final estimate = widget.order.estimatedFulfillmentAt;
    if (estimate != null) {
      final minutes = estimate.difference(widget.now()).inMinutes;
      if (minutes > 0) _estimateController.text = '$minutes';
    }
  }

  @override
  void didUpdateWidget(covariant KitchenOrderUpdateScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.order.status == widget.order.status &&
        oldWidget.order.fulfillmentMethod == widget.order.fulfillmentMethod) {
      return;
    }

    final allowedStatuses = _allowedStatuses;
    if (!allowedStatuses.contains(_selectedStatus)) {
      _selectedStatus = allowedStatuses.firstOrNull;
    }
  }

  @override
  void dispose() {
    _estimateController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Update order ${widget.order.shortId}')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 760),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _OrderOverview(order: widget.order),
                    const SizedBox(height: 20),
                    Text(
                      'Kitchen update',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 12),
                    if (_allowedStatuses.isEmpty)
                      const Card(
                        child: Padding(
                          padding: EdgeInsets.all(18),
                          child: Text(
                            'This order has no available status updates.',
                          ),
                        ),
                      )
                    else ...[
                      DropdownButtonFormField<StaffOrderStatus>(
                        key: const Key('staff-order-status'),
                        initialValue: _selectedStatus,
                        decoration: const InputDecoration(
                          labelText: 'New status',
                          border: OutlineInputBorder(),
                        ),
                        items: [
                          for (final status in _allowedStatuses)
                            DropdownMenuItem(
                              value: status,
                              child: Text(status.label),
                            ),
                        ],
                        onChanged: widget.isSubmitting
                            ? null
                            : (value) =>
                                  setState(() => _selectedStatus = value),
                      ),
                      const SizedBox(height: 14),
                      TextFormField(
                        key: const Key('estimate-minutes'),
                        controller: _estimateController,
                        decoration: const InputDecoration(
                          labelText: 'Estimated minutes from now (optional)',
                          helperText:
                              'A revised estimate will be visible to the customer.',
                          border: OutlineInputBorder(),
                        ),
                        keyboardType: TextInputType.number,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                        ],
                        validator: (value) {
                          if (value == null || value.isEmpty) return null;
                          final minutes = int.tryParse(value);
                          if (minutes == null ||
                              minutes < 1 ||
                              minutes > 1440) {
                            return 'Enter a value from 1 to 1440 minutes.';
                          }
                          return null;
                        },
                      ),
                      if (widget.errorMessage case final message?) ...[
                        const SizedBox(height: 12),
                        Text(
                          message,
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.error,
                          ),
                        ),
                      ],
                      const SizedBox(height: 18),
                      FilledButton.icon(
                        onPressed: widget.isSubmitting ? null : _submit,
                        icon: widget.isSubmitting
                            ? const SizedBox.square(
                                dimension: 18,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                ),
                              )
                            : const Icon(Icons.send_outlined),
                        label: const Text('Save status update'),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _submit() {
    if (!_formKey.currentState!.validate() || _selectedStatus == null) return;
    final rawMinutes = _estimateController.text;
    final estimatedAt = rawMinutes.isEmpty
        ? null
        : widget.now().toUtc().add(Duration(minutes: int.parse(rawMinutes)));
    widget.onSubmitUpdate(
      StaffStatusUpdateDraft(
        status: _selectedStatus!,
        estimatedFulfillmentAt: estimatedAt,
      ),
    );
  }
}

class _OrderOverview extends StatelessWidget {
  const _OrderOverview({required this.order});

  final StaffQueueOrder order;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${order.fulfillmentMethod.label} • ${order.status.label}',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 10),
            for (final line in order.lines)
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text([
                  '${line.quantity}× ${line.name}',
                  if (line.optionLabels.isNotEmpty) line.optionLabels.join(', '),
                ].join('\n')),
              ),
          ],
        ),
      ),
    );
  }
}
