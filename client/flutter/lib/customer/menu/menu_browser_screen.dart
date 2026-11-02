import 'package:flutter/material.dart';

import '../locations/location_models.dart';
import 'menu_models.dart';

class MenuBrowserScreen extends StatelessWidget {
  const MenuBrowserScreen({
    required this.location,
    required this.items,
    required this.onChangeLocation,
    this.onItemSelected,
    this.isLoading = false,
    this.errorMessage,
    this.onRetry,
    super.key,
  });

  final RestaurantLocation location;
  final List<CustomerMenuItem> items;
  final VoidCallback onChangeLocation;
  final ValueChanged<CustomerMenuItem>? onItemSelected;
  final bool isLoading;
  final String? errorMessage;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(location.name),
        leading: IconButton(
          tooltip: 'Change location',
          onPressed: onChangeLocation,
          icon: const Icon(Icons.arrow_back),
        ),
      ),
      body: SafeArea(child: _buildBody(context)),
    );
  }

  Widget _buildBody(BuildContext context) {
    if (isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (errorMessage != null) {
      return _MenuMessageState(
        icon: Icons.cloud_off_outlined,
        title: 'Menu could not be loaded',
        message: errorMessage!,
        onRetry: onRetry,
      );
    }
    if (items.isEmpty) {
      return const _MenuMessageState(
        icon: Icons.menu_book_outlined,
        title: 'No menu items are available',
        message: 'Please choose another location or check again later.',
      );
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth >= 920 ? 2 : 1;
        final horizontalPadding = constraints.maxWidth >= 720 ? 28.0 : 16.0;
        return CustomScrollView(
          slivers: [
            SliverToBoxAdapter(
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 1180),
                  child: Padding(
                    padding: EdgeInsets.fromLTRB(
                      horizontalPadding,
                      20,
                      horizontalPadding,
                      12,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Browse menu',
                          style: Theme.of(context).textTheme.headlineMedium,
                        ),
                        const SizedBox(height: 6),
                        Text(
                          '${location.type.label} • ${location.serviceAvailability.label}',
                        ),
                        if (!location.canAcceptOrders) ...[
                          const SizedBox(height: 16),
                          _OrderingAvailabilityNotice(location: location),
                        ],
                        const SizedBox(height: 16),
                        const _DietaryDisclosure(),
                      ],
                    ),
                  ),
                ),
              ),
            ),
            SliverPadding(
              padding: EdgeInsets.fromLTRB(
                horizontalPadding,
                4,
                horizontalPadding,
                28,
              ),
              sliver: SliverGrid.builder(
                itemCount: items.length,
                gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: columns,
                  mainAxisSpacing: 16,
                  crossAxisSpacing: 16,
                  mainAxisExtent: 410,
                ),
                itemBuilder: (context, index) => _MenuItemCard(
                  item: items[index],
                  onPressed: items[index].available && onItemSelected != null
                      ? () => onItemSelected!(items[index])
                      : null,
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _OrderingAvailabilityNotice extends StatelessWidget {
  const _OrderingAvailabilityNotice({required this.location});

  final RestaurantLocation location;

  @override
  Widget build(BuildContext context) {
    final reason = location.locationStale
        ? "this food truck's location has not been confirmed recently"
        : 'this location is ${location.serviceAvailability.label.toLowerCase()}';
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.errorContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.block_outlined,
              size: 21,
              color: Theme.of(context).colorScheme.onErrorContainer,
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'Ordering is currently unavailable because $reason. '
                'You can still browse the menu.',
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DietaryDisclosure extends StatelessWidget {
  const _DietaryDisclosure();

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: const Padding(
        padding: EdgeInsets.all(14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(Icons.info_outline, size: 21),
            SizedBox(width: 10),
            Expanded(
              child: Text(
                'Dietary labels are informational and are not an allergen-free guarantee. '
                'For a serious allergy, confirm ingredients and preparation with staff.',
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MenuItemCard extends StatelessWidget {
  const _MenuItemCard({required this.item, required this.onPressed});

  final CustomerMenuItem item;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final allergenText = item.allergenInformation?.trim();
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onPressed,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Text(item.name, style: theme.textTheme.titleLarge),
                  ),
                  const SizedBox(width: 12),
                  Text(
                    item.price.formatted,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              if (item.description case final String description
                  when description.trim().isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(description),
              ],
              const SizedBox(height: 10),
              if (!item.available)
                Chip(
                  avatar: const Icon(Icons.block, size: 18),
                  label: const Text('Currently unavailable'),
                  backgroundColor: theme.colorScheme.errorContainer,
                )
              else if (item.dietaryAttributes.isNotEmpty)
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: [
                    for (final attribute in item.dietaryAttributes)
                      Chip(label: Text(attribute)),
                  ],
                ),
              const SizedBox(height: 10),
              _OptionSummary(groups: item.options),
              const SizedBox(height: 10),
              _NutritionSummary(nutrition: item.nutrition),
              const SizedBox(height: 8),
              Text(
                allergenText == null || allergenText.isEmpty
                    ? 'Allergen information is not available. Ask staff before ordering.'
                    : 'Allergens: $allergenText',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: allergenText == null || allergenText.isEmpty
                      ? theme.colorScheme.error
                      : null,
                ),
              ),
              const Spacer(),
              if (item.available && onPressed != null)
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton.icon(
                    onPressed: onPressed,
                    icon: const Icon(Icons.tune),
                    label: Text(
                      item.options.isEmpty ? 'View item' : 'View options',
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _OptionSummary extends StatelessWidget {
  const _OptionSummary({required this.groups});

  final List<MenuOptionGroup> groups;

  @override
  Widget build(BuildContext context) {
    if (groups.isEmpty) {
      return const Text('No customization options');
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Options', style: Theme.of(context).textTheme.labelLarge),
        const SizedBox(height: 4),
        for (final group in groups)
          Padding(
            padding: const EdgeInsets.only(bottom: 3),
            child: Text(
              '${group.name}${group.required ? ' (required)' : ''}: '
              '${group.choices.map(_choiceLabel).join(', ')}',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ),
      ],
    );
  }

  String _choiceLabel(MenuOptionChoice choice) {
    final adjustment = choice.priceAdjustment;
    if (adjustment == null || adjustment.amountMinor == 0) {
      return choice.name;
    }
    return '${choice.name} (+${adjustment.formatted})';
  }
}

class _NutritionSummary extends StatelessWidget {
  const _NutritionSummary({required this.nutrition});

  final NutritionFacts? nutrition;

  @override
  Widget build(BuildContext context) {
    final values = nutrition?.values ?? const <String, String>{};
    if (values.isEmpty) {
      return Text(
        'Nutrition information is not available for this item.',
        style: Theme.of(context).textTheme.bodySmall,
      );
    }
    return Wrap(
      spacing: 12,
      runSpacing: 4,
      children: [
        for (final entry in values.entries)
          Text('${_readableLabel(entry.key)}: ${entry.value}'),
      ],
    );
  }

  String _readableLabel(String value) {
    final withSpaces = value.replaceAllMapped(
      RegExp(r'([a-z])([A-Z])'),
      (match) => '${match.group(1)} ${match.group(2)}',
    );
    return '${withSpaces[0].toUpperCase()}${withSpaces.substring(1)}';
  }
}

class _MenuMessageState extends StatelessWidget {
  const _MenuMessageState({
    required this.icon,
    required this.title,
    required this.message,
    this.onRetry,
  });

  final IconData icon;
  final String title;
  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 48),
            const SizedBox(height: 14),
            Text(title, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            Text(message, textAlign: TextAlign.center),
            if (onRetry != null) ...[
              const SizedBox(height: 16),
              FilledButton(onPressed: onRetry, child: const Text('Try again')),
            ],
          ],
        ),
      ),
    );
  }
}
