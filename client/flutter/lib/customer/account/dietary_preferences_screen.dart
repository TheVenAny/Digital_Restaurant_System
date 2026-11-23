import 'package:flutter/material.dart';

import 'account_models.dart';

class DietaryPreferencesScreen extends StatefulWidget {
  const DietaryPreferencesScreen({
    required this.preferences,
    required this.onSave,
    this.isSaving = false,
    this.errorMessage,
    super.key,
  });

  final CustomerPreferenceSnapshot preferences;
  final ValueChanged<CustomerPreferenceDraft> onSave;
  final bool isSaving;
  final String? errorMessage;

  @override
  State<DietaryPreferencesScreen> createState() =>
      _DietaryPreferencesScreenState();
}

class _DietaryPreferencesScreenState extends State<DietaryPreferencesScreen> {
  late Set<DietaryPreference> _selected;

  @override
  void initState() {
    super.initState();
    _selected = {...widget.preferences.dietaryPreferences};
  }

  @override
  void didUpdateWidget(covariant DietaryPreferencesScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.preferences != widget.preferences && !widget.isSaving) {
      _selected = {...widget.preferences.dietaryPreferences};
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Dietary preferences')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(
              'Personalize menu matches',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 8),
            const Text(
              'Choose preferences you would like the menu to highlight.',
            ),
            const SizedBox(height: 16),
            Card(
              color: Theme.of(context).colorScheme.errorContainer,
              child: const ListTile(
                leading: Icon(Icons.health_and_safety_outlined),
                title: Text('Preferences are not an allergen-safety guarantee'),
                subtitle: Text(
                  'Ingredients and preparation can change. Confirm critical allergy concerns with restaurant staff before ordering.',
                ),
              ),
            ),
            const SizedBox(height: 12),
            Card(
              child: Column(
                children: [
                  for (final preference in DietaryPreference.values)
                    SwitchListTile(
                      key: Key('preference-${preference.wireName}'),
                      title: Text(preference.label),
                      value: _selected.contains(preference),
                      onChanged: widget.isSaving
                          ? null
                          : (enabled) {
                              setState(() {
                                if (enabled) {
                                  _selected.add(preference);
                                } else {
                                  _selected.remove(preference);
                                }
                              });
                            },
                    ),
                ],
              ),
            ),
            if (widget.errorMessage case final message?) ...[
              const SizedBox(height: 10),
              Text(
                message,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 16),
            FilledButton.icon(
              key: const Key('save-preferences'),
              onPressed: widget.isSaving
                  ? null
                  : () => widget.onSave(CustomerPreferenceDraft(_selected)),
              icon: widget.isSaving
                  ? const SizedBox.square(
                      dimension: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: const Text('Save preferences'),
            ),
          ],
        ),
      ),
    );
  }
}
