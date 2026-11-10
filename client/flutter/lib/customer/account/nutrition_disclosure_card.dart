import 'package:flutter/material.dart';

import 'account_models.dart';

class NutritionDisclosureCard extends StatelessWidget {
  const NutritionDisclosureCard({required this.disclosure, super.key});

  final NutritionDisclosure disclosure;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              disclosure.itemName,
              style: Theme.of(context).textTheme.titleLarge,
            ),
            if (disclosure.preferenceMatches.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  for (final match in disclosure.preferenceMatches)
                    Chip(label: Text('Preference match: $match')),
                ],
              ),
              const SizedBox(height: 6),
              const Text(
                'A preference match does not guarantee allergen safety.',
              ),
            ],
            const Divider(height: 24),
            Text('Nutrition', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 6),
            if (!disclosure.hasNutrition)
              const Text('Nutrition information is currently unknown.')
            else
              for (final entry in disclosure.nutritionValues.entries)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 2),
                  child: Row(
                    children: [
                      Expanded(child: Text(entry.key)),
                      Text(entry.value),
                    ],
                  ),
                ),
            const SizedBox(height: 14),
            Text(
              'Allergen information',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 6),
            Text(
              disclosure.hasAllergenInformation
                  ? disclosure.allergenInformation!
                  : 'Allergen information is currently unknown. Ask staff before ordering if you have an allergy.',
            ),
          ],
        ),
      ),
    );
  }
}
