import 'package:flutter/material.dart';

import 'shared/data/api_config.dart';

/// Root application shell for customer, staff, and manager experiences.
class RestaurantApp extends StatelessWidget {
  const RestaurantApp({required this.config, super.key});

  final ApiConfig config;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Digital Restaurant System',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF8A3B12)),
        useMaterial3: true,
      ),
      home: PortalHomeScreen(apiBaseUri: config.baseUri),
    );
  }
}

class PortalHomeScreen extends StatelessWidget {
  const PortalHomeScreen({required this.apiBaseUri, super.key});

  final Uri apiBaseUri;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1000),
            child: ListView(
              padding: const EdgeInsets.all(24),
              children: [
                const Icon(Icons.restaurant_menu, size: 72),
                const SizedBox(height: 16),
                Text(
                  'Digital Restaurant System',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const SizedBox(height: 8),
                Text(
                  'Choose the workspace you want to open.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyLarge,
                ),
                const SizedBox(height: 28),
                Wrap(
                  spacing: 16,
                  runSpacing: 16,
                  alignment: WrapAlignment.center,
                  children: [
                    _PortalCard(
                      key: const Key('customer-portal'),
                      icon: Icons.shopping_bag_outlined,
                      title: 'Customer',
                      description:
                          'Browse locations, menus, orders, and account tools.',
                      onOpen: () => _openWorkspace(context, 'Customer'),
                    ),
                    _PortalCard(
                      key: const Key('staff-portal'),
                      icon: Icons.room_service_outlined,
                      title: 'Staff',
                      description:
                          'Open authorized order and table-service tools.',
                      onOpen: () => _openWorkspace(context, 'Staff'),
                    ),
                    _PortalCard(
                      key: const Key('manager-portal'),
                      icon: Icons.manage_accounts_outlined,
                      title: 'Manager',
                      description:
                          'Open location operations and inventory tools.',
                      onOpen: () => _openWorkspace(context, 'Manager'),
                    ),
                  ],
                ),
                const SizedBox(height: 28),
                Text(
                  'API: $apiBaseUri',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _openWorkspace(BuildContext context, String role) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => _WorkspaceScreen(role: role)),
    );
  }
}

class _PortalCard extends StatelessWidget {
  const _PortalCard({
    required this.icon,
    required this.title,
    required this.description,
    required this.onOpen,
    super.key,
  });

  final IconData icon;
  final String title;
  final String description;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 280,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 40),
              const SizedBox(height: 14),
              Text(title, style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              Text(description),
              const SizedBox(height: 18),
              FilledButton(onPressed: onOpen, child: const Text('Open')),
            ],
          ),
        ),
      ),
    );
  }
}

class _WorkspaceScreen extends StatelessWidget {
  const _WorkspaceScreen({required this.role});

  final String role;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('$role workspace')),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.account_tree_outlined, size: 48),
                    const SizedBox(height: 14),
                    Text(
                      '$role workspace is ready to connect',
                      style: Theme.of(context).textTheme.titleLarge,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 10),
                    const Text(
                      'The feature screens are implemented. Authentication and final route composition must be connected to the running API before protected data can load.',
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
