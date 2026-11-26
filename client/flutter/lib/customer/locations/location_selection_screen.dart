import 'package:flutter/material.dart';

import 'location_models.dart';

class LocationSelectionScreen extends StatelessWidget {
  const LocationSelectionScreen({
    required this.locations,
    required this.onLocationSelected,
    this.isLoading = false,
    this.errorMessage,
    this.onRetry,
    super.key,
  });

  final List<RestaurantLocation> locations;
  final ValueChanged<RestaurantLocation> onLocationSelected;
  final bool isLoading;
  final String? errorMessage;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Choose a location'),
        actions: [
          if (onRetry != null)
            IconButton(
              tooltip: 'Refresh locations',
              onPressed: isLoading ? null : onRetry,
              icon: const Icon(Icons.refresh),
            ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1100),
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: _buildBody(context),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildBody(BuildContext context) {
    if (isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (errorMessage != null) {
      return _MessageState(
        icon: Icons.cloud_off_outlined,
        title: 'Locations could not be loaded',
        message: errorMessage!,
        actionLabel: onRetry == null ? null : 'Try again',
        onAction: onRetry,
      );
    }
    if (locations.isEmpty) {
      return const _MessageState(
        icon: Icons.store_mall_directory_outlined,
        title: 'No locations are available',
        message: 'Please check again later.',
      );
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth >= 760 ? 2 : 1;
        const spacing = 14.0;
        final cardWidth =
            (constraints.maxWidth - spacing * (columns - 1)) / columns;
        return ListView(
          children: [
            Padding(
              padding: const EdgeInsets.only(bottom: 18),
              child: Text(
                'Choose a restaurant or food truck to browse its menu. '
                'Current ordering availability is shown for each location.',
                style: Theme.of(context).textTheme.bodyLarge,
              ),
            ),
            Wrap(
              spacing: spacing,
              runSpacing: spacing,
              children: [
                for (final location in locations)
                  SizedBox(
                    width: cardWidth,
                    child: _LocationCard(
                      location: location,
                      onPressed: () => onLocationSelected(location),
                    ),
                  ),
              ],
            ),
          ],
        );
      },
    );
  }
}

class _LocationCard extends StatelessWidget {
  const _LocationCard({required this.location, required this.onPressed});

  final RestaurantLocation location;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final isOpen = location.canAcceptOrders;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onPressed,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    location.type == RestaurantLocationType.restaurant
                        ? Icons.restaurant_outlined
                        : Icons.local_shipping_outlined,
                    size: 28,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      location.name,
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(location.type.label),
              const SizedBox(height: 12),
              if (location.locationStale) ...[
                Row(
                  children: [
                    Icon(
                      Icons.location_off_outlined,
                      size: 18,
                      color: colorScheme.error,
                    ),
                    const SizedBox(width: 6),
                    const Expanded(child: Text('Location update is stale')),
                  ],
                ),
                const SizedBox(height: 8),
              ],
              if (location.type == RestaurantLocationType.foodTruck &&
                  location.coordinates != null) ...[
                Text(
                  '${location.locationStale ? 'Last reported position' : 'Current position'}: '
                  '${location.coordinates!.latitude.toStringAsFixed(4)}, '
                  '${location.coordinates!.longitude.toStringAsFixed(4)}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                if (location.locationUpdatedAt != null)
                  Text(
                    'Updated ${_formatFreshness(location.locationUpdatedAt!)}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                const SizedBox(height: 8),
              ],
              Row(
                children: [
                  Container(
                    width: 9,
                    height: 9,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: isOpen ? Colors.green : colorScheme.error,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      location.locationStale
                          ? 'Ordering unavailable'
                          : location.serviceAvailability.label,
                      style: Theme.of(context).textTheme.labelLarge,
                    ),
                  ),
                  const Icon(Icons.chevron_right),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  String _formatFreshness(DateTime updatedAt) {
    final age = DateTime.now().toUtc().difference(updatedAt.toUtc());
    if (age.isNegative || age.inMinutes < 1) return 'just now';
    if (age.inMinutes < 60) return '${age.inMinutes} min ago';
    return '${age.inHours} hr ago';
  }
}

class _MessageState extends StatelessWidget {
  const _MessageState({
    required this.icon,
    required this.title,
    required this.message,
    this.actionLabel,
    this.onAction,
  });

  final IconData icon;
  final String title;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 48),
          const SizedBox(height: 14),
          Text(title, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 8),
          Text(message, textAlign: TextAlign.center),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 16),
            FilledButton(onPressed: onAction, child: Text(actionLabel!)),
          ],
        ],
      ),
    );
  }
}
