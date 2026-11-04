import 'package:flutter/material.dart';

import '../menu/menu_models.dart';
import 'dining_models.dart';
import 'table_access_notice.dart';

class TableOrderReviewScreen extends StatelessWidget {
  const TableOrderReviewScreen({
    required this.session,
    required this.lines,
    required this.total,
    required this.onSubmitOrder,
    this.onBack,
    this.isSubmitting = false,
    this.submissionError,
    super.key,
  });

  final DiningTableSession session;
  final List<DiningCartLine> lines;
  final MenuMoney total;
  final VoidCallback onSubmitOrder;
  final VoidCallback? onBack;
  final bool isSubmitting;
  final String? submissionError;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Review table order'),
        leading: onBack == null
            ? null
            : IconButton(
                tooltip: 'Back to menu',
                onPressed: onBack,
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
                    '${session.locationName} • ${session.tableLabel}',
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  if (!session.canUseDigitalService) ...[
                    const SizedBox(height: 14),
                    TableAccessNotice(session: session),
                  ],
                  const SizedBox(height: 16),
                  if (lines.isEmpty)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: Text(
                          'Your table order is empty. Return to the menu to add items.',
                          textAlign: TextAlign.center,
                        ),
                      ),
                    )
                  else
                    for (final line in lines) ...[
                      _DiningOrderLineCard(line: line),
                      const SizedBox(height: 10),
                    ],
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(18),
                      child: Row(
                        children: [
                          Text(
                            'Order total',
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          const Spacer(),
                          Text(
                            total.formatted,
                            style: Theme.of(context).textTheme.titleMedium
                                ?.copyWith(fontWeight: FontWeight.bold),
                          ),
                        ],
                      ),
                    ),
                  ),
                  if (submissionError case final error?) ...[
                    const SizedBox(height: 10),
                    Text(
                      error,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ],
                  const SizedBox(height: 16),
                  FilledButton.icon(
                    onPressed:
                        lines.isNotEmpty &&
                            session.canUseDigitalService &&
                            !isSubmitting
                        ? onSubmitOrder
                        : null,
                    icon: isSubmitting
                        ? const SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.send_outlined),
                    label: Text(
                      isSubmitting ? 'Sending order…' : 'Send order to kitchen',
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

class _DiningOrderLineCard extends StatelessWidget {
  const _DiningOrderLineCard({required this.line});

  final DiningCartLine line;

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
                  if (line.selectedOptionLabels.isNotEmpty)
                    Text(line.selectedOptionLabels.join(', ')),
                  if (line.notes case final notes? when notes.trim().isNotEmpty)
                    Text('Note: $notes'),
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
