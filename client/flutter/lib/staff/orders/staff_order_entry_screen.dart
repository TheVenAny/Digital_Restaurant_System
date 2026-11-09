import 'package:flutter/material.dart';

import 'staff_order_models.dart';

class StaffOrderEntryScreen extends StatefulWidget {
  const StaffOrderEntryScreen({
    required this.locationId,
    required this.locationName,
    required this.lines,
    required this.onAddItem,
    required this.onRemoveItem,
    required this.onSubmitOrder,
    this.isSubmitting = false,
    this.errorMessage,
    super.key,
  });

  final String locationId;
  final String locationName;
  final List<StaffOrderLine> lines;
  final VoidCallback onAddItem;
  final ValueChanged<int> onRemoveItem;
  final ValueChanged<StaffEnteredOrderDraft> onSubmitOrder;
  final bool isSubmitting;
  final String? errorMessage;

  @override
  State<StaffOrderEntryScreen> createState() => _StaffOrderEntryScreenState();
}

class _StaffOrderEntryScreenState extends State<StaffOrderEntryScreen> {
  StaffOrderSource _source = StaffOrderSource.phone;
  StaffFulfillmentMethod _fulfillment = StaffFulfillmentMethod.pickup;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Record staff order')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 800),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    widget.locationName,
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'This order will be added to this location’s fulfillment queue.',
                  ),
                  const SizedBox(height: 18),
                  DropdownButtonFormField<StaffOrderSource>(
                    key: const Key('staff-order-source'),
                    initialValue: _source,
                    decoration: const InputDecoration(
                      labelText: 'Order source',
                      border: OutlineInputBorder(),
                    ),
                    items: [
                      for (final source in StaffOrderSource.values)
                        DropdownMenuItem(
                          value: source,
                          child: Text(source.label),
                        ),
                    ],
                    onChanged: widget.isSubmitting
                        ? null
                        : (value) {
                            if (value != null) setState(() => _source = value);
                          },
                  ),
                  const SizedBox(height: 14),
                  DropdownButtonFormField<StaffFulfillmentMethod>(
                    key: const Key('staff-order-fulfillment'),
                    initialValue: _fulfillment,
                    decoration: const InputDecoration(
                      labelText: 'Fulfillment method',
                      border: OutlineInputBorder(),
                    ),
                    items: [
                      for (final method in StaffFulfillmentMethod.values)
                        DropdownMenuItem(
                          value: method,
                          child: Text(method.label),
                        ),
                    ],
                    onChanged: widget.isSubmitting
                        ? null
                        : (value) {
                            if (value != null) {
                              setState(() => _fulfillment = value);
                            }
                          },
                  ),
                  const SizedBox(height: 22),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          'Order items',
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                      ),
                      OutlinedButton.icon(
                        onPressed: widget.isSubmitting
                            ? null
                            : widget.onAddItem,
                        icon: const Icon(Icons.add),
                        label: const Text('Add menu item'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  if (widget.lines.isEmpty)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(18),
                        child: Text(
                          'Add at least one item to record the order.',
                        ),
                      ),
                    )
                  else
                    for (final (index, line) in widget.lines.indexed)
                      _EntryLineCard(
                        line: line,
                        onRemove: widget.isSubmitting
                            ? null
                            : () => widget.onRemoveItem(index),
                      ),
                  if (widget.errorMessage case final message?) ...[
                    const SizedBox(height: 10),
                    Text(
                      message,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ],
                  const SizedBox(height: 18),
                  FilledButton.icon(
                    onPressed: widget.lines.isEmpty || widget.isSubmitting
                        ? null
                        : _submit,
                    icon: widget.isSubmitting
                        ? const SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.playlist_add_check),
                    label: const Text('Add order to queue'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _submit() {
    widget.onSubmitOrder(
      StaffEnteredOrderDraft(
        locationId: widget.locationId,
        source: _source,
        fulfillmentMethod: _fulfillment,
        lines: widget.lines,
      ),
    );
  }
}

class _EntryLineCard extends StatelessWidget {
  const _EntryLineCard({required this.line, required this.onRemove});

  final StaffOrderLine line;
  final VoidCallback? onRemove;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        leading: CircleAvatar(child: Text('${line.quantity}×')),
        title: Text(line.name),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (line.optionLabels.isNotEmpty)
              Text(line.optionLabels.join(', ')),
            if (line.notes?.trim().isNotEmpty == true)
              Text('Note: ${line.notes!.trim()}'),
          ],
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (line.lineTotal case final total?) Text(total.formatted),
            IconButton(
              tooltip: 'Remove ${line.name}',
              onPressed: onRemove,
              icon: const Icon(Icons.delete_outline),
            ),
          ],
        ),
      ),
    );
  }
}
