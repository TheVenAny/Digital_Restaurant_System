import 'package:flutter/material.dart';

import '../menu/menu_models.dart';
import 'dining_models.dart';
import 'table_access_notice.dart';

class DineInMenuScreen extends StatelessWidget {
  const DineInMenuScreen({
    required this.session,
    required this.items,
    required this.onAddItem,
    required this.onViewOrder,
    required this.onRequestAssistance,
    required this.onViewBill,
    this.cartItemCount = 0,
    super.key,
  });

  final DiningTableSession session;
  final List<CustomerMenuItem> items;
  final ValueChanged<CustomerMenuItem> onAddItem;
  final VoidCallback onViewOrder;
  final VoidCallback onRequestAssistance;
  final VoidCallback onViewBill;
  final int cartItemCount;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('${session.tableLabel} menu'),
        actions: [
          IconButton(
            tooltip: 'Request assistance',
            onPressed: session.canUseDigitalService
                ? onRequestAssistance
                : null,
            icon: const Icon(Icons.support_agent),
          ),
          IconButton(
            tooltip: 'View bill',
            onPressed: session.canUseDigitalService ? onViewBill : null,
            icon: const Icon(Icons.receipt_long_outlined),
          ),
          Badge(
            isLabelVisible: cartItemCount > 0,
            label: Text('$cartItemCount'),
            child: IconButton(
              tooltip: 'Review table order',
              onPressed: session.canUseDigitalService && cartItemCount > 0
                  ? onViewOrder
                  : null,
              icon: const Icon(Icons.shopping_cart_outlined),
            ),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final columns = constraints.maxWidth >= 900 ? 2 : 1;
            return CustomScrollView(
              slivers: [
                SliverToBoxAdapter(
                  child: Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 1180),
                      child: Padding(
                        padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(
                              session.locationName,
                              style: Theme.of(context).textTheme.headlineSmall,
                            ),
                            const SizedBox(height: 4),
                            Text('Ordering for ${session.tableLabel}'),
                            if (!session.canUseDigitalService) ...[
                              const SizedBox(height: 14),
                              TableAccessNotice(session: session),
                            ],
                            const SizedBox(height: 14),
                            const _DineInDisclosure(),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
                if (items.isEmpty)
                  const SliverFillRemaining(
                    hasScrollBody: false,
                    child: Center(child: Text('No menu items are available.')),
                  )
                else
                  SliverPadding(
                    padding: const EdgeInsets.fromLTRB(20, 4, 20, 28),
                    sliver: SliverGrid.builder(
                      itemCount: items.length,
                      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: columns,
                        mainAxisSpacing: 14,
                        crossAxisSpacing: 14,
                        mainAxisExtent: 350,
                      ),
                      itemBuilder: (context, index) {
                        final item = items[index];
                        return _DineInMenuCard(
                          item: item,
                          onAdd: item.available && session.canUseDigitalService
                              ? () => onAddItem(item)
                              : null,
                        );
                      },
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DineInDisclosure extends StatelessWidget {
  const _DineInDisclosure();

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: const Padding(
        padding: EdgeInsets.all(14),
        child: Text(
          'Dietary labels are informational, not an allergen-free guarantee. '
          'For serious allergies, ask staff before ordering.',
        ),
      ),
    );
  }
}

class _DineInMenuCard extends StatelessWidget {
  const _DineInMenuCard({required this.item, required this.onAdd});

  final CustomerMenuItem item;
  final VoidCallback? onAdd;

  @override
  Widget build(BuildContext context) {
    final allergen = item.allergenInformation?.trim();
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Text(
                    item.name,
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                ),
                Text(
                  item.price.formatted,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ],
            ),
            if (item.description case final description?) ...[
              const SizedBox(height: 8),
              Text(description, maxLines: 2, overflow: TextOverflow.ellipsis),
            ],
            const SizedBox(height: 10),
            if (!item.available)
              const Chip(label: Text('Currently unavailable'))
            else if (item.dietaryAttributes.isNotEmpty)
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  for (final attribute in item.dietaryAttributes)
                    Chip(label: Text(attribute)),
                ],
              ),
            const SizedBox(height: 8),
            Text(
              item.options.isEmpty
                  ? 'No customization options'
                  : 'Options: ${item.options.map((group) => group.name).join(', ')}',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 8),
            Text(
              item.nutrition == null || item.nutrition!.values.isEmpty
                  ? 'Nutrition information is not available.'
                  : item.nutrition!.values.entries
                        .map((entry) => '${entry.key}: ${entry.value}')
                        .join(' • '),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 8),
            Text(
              allergen == null || allergen.isEmpty
                  ? 'Allergen information is not available. Ask staff.'
                  : 'Allergens: $allergen',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const Spacer(),
            Align(
              alignment: Alignment.centerRight,
              child: FilledButton.icon(
                onPressed: onAdd,
                icon: const Icon(Icons.add),
                label: Text(item.options.isEmpty ? 'Add item' : 'Customize'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
