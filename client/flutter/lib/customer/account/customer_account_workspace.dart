import 'dart:async';

import 'package:flutter/material.dart';

import '../customer_api.dart';
import '../menu/menu_models.dart';
import 'account_api.dart';
import 'account_controller.dart';
import 'account_models.dart';
import 'dietary_preferences_screen.dart';
import 'nutrition_disclosure_card.dart';
import 'order_history_screen.dart';
import 'rewards_screen.dart';

class CustomerAccountWorkspace extends StatefulWidget {
  const CustomerAccountWorkspace({
    required this.accountApi,
    required this.customerApi,
    required this.signedIn,
    required this.onSignIn,
    required this.onSignOut,
    super.key,
  });

  final CustomerAccountApi accountApi;
  final CustomerApiClient customerApi;
  final bool signedIn;
  final Future<void> Function(String accessToken) onSignIn;
  final VoidCallback onSignOut;

  @override
  State<CustomerAccountWorkspace> createState() =>
      _CustomerAccountWorkspaceState();
}

class _CustomerAccountWorkspaceState extends State<CustomerAccountWorkspace> {
  final _tokenController = TextEditingController();
  late final CustomerAccountController _controller;
  late bool _signedIn;
  bool _signingIn = false;
  String? _signInError;

  @override
  void initState() {
    super.initState();
    _signedIn = widget.signedIn;
    _controller = CustomerAccountController(gateway: widget.accountApi);
    if (_signedIn) unawaited(_controller.loadPreferences());
  }

  @override
  void dispose() {
    _tokenController.dispose();
    _controller.dispose();
    super.dispose();
  }

  Future<void> _signIn() async {
    final token = _tokenController.text.trim();
    if (token.isEmpty || _signingIn) {
      setState(() => _signInError = 'Enter your customer access token.');
      return;
    }
    setState(() {
      _signingIn = true;
      _signInError = null;
    });
    await widget.onSignIn(token);
    await _controller.loadPreferences();
    if (!mounted) return;
    if (_controller.errorMessage != null) {
      widget.onSignOut();
      setState(() {
        _signingIn = false;
        _signInError = _controller.errorMessage;
      });
      return;
    }
    _tokenController.clear();
    setState(() {
      _signedIn = true;
      _signingIn = false;
    });
  }

  void _signOut() {
    widget.onSignOut();
    setState(() {
      _signedIn = false;
      _signInError = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    if (!_signedIn) return _buildSignIn();
    return Scaffold(
      appBar: AppBar(
        title: const Text('Customer account'),
        actions: [
          TextButton.icon(
            key: const Key('customer-account-sign-out'),
            onPressed: _signOut,
            icon: const Icon(Icons.logout),
            label: const Text('Sign out'),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Text(
            'Account tools',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          const Text(
            'Signing in adds account history, preferences, and rewards. Guest ordering remains available after sign-out.',
          ),
          const SizedBox(height: 16),
          ListTile(
            leading: const Icon(Icons.tune_outlined),
            title: const Text('Dietary preferences'),
            subtitle: const Text(
              'Informational matches, not allergy guarantees',
            ),
            trailing: const Icon(Icons.chevron_right),
            onTap: _openPreferences,
          ),
          ListTile(
            leading: const Icon(Icons.health_and_safety_outlined),
            title: const Text('Nutrition and allergens'),
            trailing: const Icon(Icons.chevron_right),
            onTap: _openNutrition,
          ),
          ListTile(
            leading: const Icon(Icons.history),
            title: const Text('Order history'),
            trailing: const Icon(Icons.chevron_right),
            onTap: _openHistory,
          ),
          ListTile(
            leading: const Icon(Icons.card_giftcard_outlined),
            title: const Text('Rewards'),
            trailing: const Icon(Icons.chevron_right),
            onTap: _openRewards,
          ),
        ],
      ),
    );
  }

  Widget _buildSignIn() {
    return Scaffold(
      appBar: AppBar(title: const Text('Optional customer sign in')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Icon(Icons.person_outline, size: 64),
                  const SizedBox(height: 16),
                  Text(
                    'Use your customer account',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'An account is optional. You can return and place a guest order without signing in.',
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 20),
                  TextField(
                    key: const Key('customer-account-token'),
                    controller: _tokenController,
                    obscureText: true,
                    decoration: const InputDecoration(
                      labelText: 'Customer access token',
                      border: OutlineInputBorder(),
                    ),
                    onSubmitted: (_) => _signIn(),
                  ),
                  if (_signInError case final message?) ...[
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
                    key: const Key('customer-account-sign-in'),
                    onPressed: _signingIn ? null : _signIn,
                    icon: _signingIn
                        ? const SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.login),
                    label: Text(_signingIn ? 'Checking account…' : 'Sign in'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _openPreferences() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => DietaryPreferencesScreen(
            preferences: _controller.preferences,
            isSaving: _controller.isBusy,
            errorMessage: _controller.errorMessage,
            onSave: (draft) async {
              await _controller.savePreferences(draft);
              if (context.mounted && _controller.errorMessage == null) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Preferences saved.')),
                );
              }
            },
          ),
        ),
      ),
    );
  }

  Future<void> _openHistory() async {
    unawaited(_controller.loadOrderHistory());
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => OrderHistoryScreen(
            orders: _controller.orders,
            isLoading: _controller.isBusy,
            errorMessage: _controller.errorMessage,
          ),
        ),
      ),
    );
  }

  Future<void> _openRewards() async {
    unawaited(_controller.loadRewards());
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AnimatedBuilder(
          animation: _controller,
          builder: (context, _) => _controller.rewards == null
              ? Scaffold(
                  appBar: AppBar(title: const Text('Rewards')),
                  body: Center(
                    child: _controller.errorMessage == null
                        ? const CircularProgressIndicator()
                        : Text(_controller.errorMessage!),
                  ),
                )
              : RewardsScreen(
                  account: _controller.rewards!,
                  isApplying: _controller.isBusy,
                  errorMessage: _controller.errorMessage,
                ),
        ),
      ),
    );
  }

  Future<void> _openNutrition() async {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => _NutritionDisclosureRoute(
          customerApi: widget.customerApi,
          preferences: _controller.preferences,
        ),
      ),
    );
  }
}

class _NutritionDisclosureRoute extends StatefulWidget {
  const _NutritionDisclosureRoute({
    required this.customerApi,
    required this.preferences,
  });

  final CustomerApiClient customerApi;
  final CustomerPreferenceSnapshot preferences;

  @override
  State<_NutritionDisclosureRoute> createState() =>
      _NutritionDisclosureRouteState();
}

class _NutritionDisclosureRouteState extends State<_NutritionDisclosureRoute> {
  List<CustomerMenuItem>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  Future<void> _load() async {
    try {
      final locations = await widget.customerApi.loadLocations();
      final menus = await Future.wait([
        for (final location in locations)
          widget.customerApi.loadMenu(location.id),
      ]);
      if (mounted) {
        setState(() => _items = menus.expand((menu) => menu).toList());
      }
    } on Object catch (error) {
      if (mounted) setState(() => _error = '$error');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Nutrition and allergens')),
      body: _items == null
          ? Center(
              child: _error == null
                  ? const CircularProgressIndicator()
                  : Text(_error!),
            )
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                for (final item in _items!)
                  NutritionDisclosureCard(
                    disclosure: NutritionDisclosure(
                      itemName: item.name,
                      nutritionValues: item.nutrition?.values ?? const {},
                      allergenInformation: item.allergenInformation,
                      preferenceMatches: [
                        for (final preference
                            in widget.preferences.dietaryPreferences)
                          if (item.dietaryAttributes.contains(
                            preference.wireName,
                          ))
                            preference.label,
                      ],
                    ),
                  ),
              ],
            ),
    );
  }
}
