final class MenuMoney {
  const MenuMoney({required this.amountMinor, required this.currency})
    : assert(amountMinor >= 0),
      assert(currency.length == 3);

  factory MenuMoney.fromJson(Map<String, Object?> json) {
    final amount = json['amountMinor'];
    final currency = json['currency'];
    if (amount is! int || amount < 0 || currency is! String) {
      throw const FormatException('Invalid menu price');
    }
    if (!RegExp(r'^[A-Z]{3}$').hasMatch(currency)) {
      throw const FormatException('Invalid currency code');
    }
    return MenuMoney(amountMinor: amount, currency: currency);
  }

  final int amountMinor;
  final String currency;

  String get formatted {
    final major = amountMinor ~/ 100;
    final minor = (amountMinor % 100).toString().padLeft(2, '0');
    final prefix = currency == 'USD' ? r'$' : '$currency ';
    return '$prefix$major.$minor';
  }
}

final class MenuOptionChoice {
  const MenuOptionChoice({
    required this.id,
    required this.name,
    this.priceAdjustment,
  });

  factory MenuOptionChoice.fromJson(Map<String, Object?> json) {
    final id = json['id'];
    final name = json['name'];
    if (id is! String || id.isEmpty || name is! String || name.isEmpty) {
      throw const FormatException('Invalid menu option choice');
    }
    final adjustment = json['priceAdjustment'];
    return MenuOptionChoice(
      id: id,
      name: name,
      priceAdjustment: adjustment is Map
          ? MenuMoney.fromJson(Map<String, Object?>.from(adjustment))
          : null,
    );
  }

  final String id;
  final String name;
  final MenuMoney? priceAdjustment;
}

final class MenuOptionGroup {
  const MenuOptionGroup({
    required this.id,
    required this.name,
    required this.choices,
    this.required = false,
    this.minSelections = 0,
    this.maxSelections = 1,
  });

  factory MenuOptionGroup.fromJson(Map<String, Object?> json) {
    final id = json['id'];
    final name = json['name'];
    final choices = json['choices'];
    if (id is! String || id.isEmpty || name is! String || name.isEmpty) {
      throw const FormatException('Invalid menu option group');
    }
    if (choices is! List) {
      throw const FormatException('Menu option choices must be a list');
    }
    return MenuOptionGroup(
      id: id,
      name: name,
      choices: choices
          .map(
            (choice) => MenuOptionChoice.fromJson(
              Map<String, Object?>.from(choice as Map),
            ),
          )
          .toList(growable: false),
      required: json['required'] == true,
      minSelections: json['minSelections'] is int
          ? json['minSelections'] as int
          : 0,
      maxSelections: json['maxSelections'] is int
          ? json['maxSelections'] as int
          : 1,
    );
  }

  final String id;
  final String name;
  final List<MenuOptionChoice> choices;
  final bool required;
  final int minSelections;
  final int maxSelections;

  int get minimum => required && minSelections == 0 ? 1 : minSelections;
}

/// Nutrition values supplied by restaurant management.
final class NutritionFacts {
  const NutritionFacts(this.values);

  factory NutritionFacts.fromJson(Map<String, Object?> json) {
    return NutritionFacts(
      Map.unmodifiable({
        for (final entry in json.entries)
          if (entry.value != null) entry.key: entry.value.toString(),
      }),
    );
  }

  final Map<String, String> values;
}

/// Customer-visible menu data from `GET /locations/{locationId}/menu`.
final class CustomerMenuItem {
  const CustomerMenuItem({
    required this.id,
    required this.name,
    required this.price,
    required this.available,
    this.description,
    this.options = const [],
    this.dietaryAttributes = const [],
    this.nutrition,
    this.allergenInformation,
  });

  factory CustomerMenuItem.fromJson(Map<String, Object?> json) {
    final id = json['id'];
    final name = json['name'];
    final price = json['price'];
    final available = json['available'];
    if (id is! String || id.isEmpty || name is! String || name.isEmpty) {
      throw const FormatException('Invalid menu item identity');
    }
    if (price is! Map || available is! bool) {
      throw const FormatException('Invalid menu item price or availability');
    }

    final options = json['options'];
    final dietaryAttributes = json['dietaryAttributes'];
    final nutrition = json['nutrition'];
    return CustomerMenuItem(
      id: id,
      name: name,
      description: json['description'] as String?,
      price: MenuMoney.fromJson(Map<String, Object?>.from(price)),
      available: available,
      options: options is List
          ? options
                .map(
                  (option) => MenuOptionGroup.fromJson(
                    Map<String, Object?>.from(option as Map),
                  ),
                )
                .toList(growable: false)
          : const [],
      dietaryAttributes: dietaryAttributes is List
          ? dietaryAttributes.whereType<String>().toList(growable: false)
          : const [],
      nutrition: nutrition is Map
          ? NutritionFacts.fromJson(Map<String, Object?>.from(nutrition))
          : null,
      allergenInformation: json['allergenInformation'] as String?,
    );
  }

  final String id;
  final String name;
  final String? description;
  final MenuMoney price;
  final bool available;
  final List<MenuOptionGroup> options;
  final List<String> dietaryAttributes;
  final NutritionFacts? nutrition;
  final String? allergenInformation;

  MenuMoney priceWithChoices(Iterable<MenuOptionChoice> choices) => MenuMoney(
    amountMinor: choices.fold(
      price.amountMinor,
      (amount, choice) => amount + (choice.priceAdjustment?.amountMinor ?? 0),
    ),
    currency: price.currency,
  );
}
