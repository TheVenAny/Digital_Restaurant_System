import '../../customer/menu/menu_models.dart';

final class ManagedMenuItem {
  const ManagedMenuItem({required this.item});

  final CustomerMenuItem item;

  ManagedMenuItem copyWith({int? amountMinor, bool? available}) {
    return ManagedMenuItem(
      item: CustomerMenuItem(
        id: item.id,
        name: item.name,
        description: item.description,
        price: MenuMoney(
          amountMinor: amountMinor ?? item.price.amountMinor,
          currency: item.price.currency,
        ),
        available: available ?? item.available,
        options: item.options,
        dietaryAttributes: item.dietaryAttributes,
        nutrition: item.nutrition,
        allergenInformation: item.allergenInformation,
      ),
    );
  }

  Map<String, Object?> toJson() => {
    'id': item.id,
    'name': item.name,
    if (item.description != null) 'description': item.description,
    'price': {
      'amountMinor': item.price.amountMinor,
      'currency': item.price.currency,
    },
    'available': item.available,
    'options': [
      for (final group in item.options)
        {
          'id': group.id,
          'name': group.name,
          'required': group.required,
          'minSelections': group.minSelections,
          'maxSelections': group.maxSelections,
          'choices': [
            for (final choice in group.choices)
              {
                'id': choice.id,
                'name': choice.name,
                if (choice.priceAdjustment case final adjustment?)
                  'priceAdjustment': {
                    'amountMinor': adjustment.amountMinor,
                    'currency': adjustment.currency,
                  },
              },
          ],
        },
    ],
    'dietaryAttributes': item.dietaryAttributes,
    if (item.nutrition case final nutrition?) 'nutrition': nutrition.values,
    if (item.allergenInformation != null)
      'allergenInformation': item.allergenInformation,
  };
}

final class StaffLocationAssignment {
  const StaffLocationAssignment({
    required this.locationId,
    required this.role,
    this.grantedAt,
    this.revokedAt,
  });

  final String locationId;
  final String role;
  final DateTime? grantedAt;
  final DateTime? revokedAt;

  bool get active => revokedAt == null;
}
