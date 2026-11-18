import 'package:flutter/material.dart';

import 'menu_models.dart';

class MealCustomizationDialog extends StatefulWidget {
  const MealCustomizationDialog({required this.item, super.key});

  final CustomerMenuItem item;

  @override
  State<MealCustomizationDialog> createState() =>
      _MealCustomizationDialogState();
}

class _MealCustomizationDialogState extends State<MealCustomizationDialog> {
  final Map<String, Set<String>> _selected = {};

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    final choices = [
      for (final group in item.options)
        for (final choice in group.choices)
          if (_selected[group.id]?.contains(choice.id) ?? false) choice,
    ];
    final canAdd = item.options.every(
      (group) => (_selected[group.id]?.length ?? 0) >= group.minimum,
    );
    final price = item.priceWithChoices(choices);

    return AlertDialog(
      title: Text('Customize ${item.name}'),
      scrollable: true,
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final group in item.options) ...[
            Text(group.name, style: Theme.of(context).textTheme.titleMedium),
            Text(
              group.minimum == 0
                  ? 'Optional · Choose up to ${group.maxSelections}'
                  : group.minimum == group.maxSelections
                  ? 'Choose ${group.minimum}'
                  : 'Choose ${group.minimum} to ${group.maxSelections}',
            ),
            for (final choice in group.choices) _buildChoice(group, choice),
            const SizedBox(height: 12),
          ],
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: canAdd ? () => Navigator.pop(context, choices) : null,
          child: Text('Add to Cart · ${price.formatted}'),
        ),
      ],
    );
  }

  Widget _buildChoice(MenuOptionGroup group, MenuOptionChoice choice) {
    final selected = _selected[group.id] ?? const <String>{};
    final checked = selected.contains(choice.id);
    final adjustment = choice.priceAdjustment;
    return CheckboxListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(
        adjustment == null || adjustment.amountMinor == 0
            ? choice.name
            : '${choice.name} (+${adjustment.formatted})',
      ),
      value: checked,
      onChanged:
          checked ||
              group.maxSelections == 1 ||
              selected.length < group.maxSelections
          ? (value) => setState(() {
              final choices = _selected.putIfAbsent(group.id, () => {});
              if (value == false) {
                choices.remove(choice.id);
              } else {
                if (group.maxSelections == 1) choices.clear();
                choices.add(choice.id);
              }
            })
          : null,
    );
  }
}
