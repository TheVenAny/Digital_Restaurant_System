import '../menu/menu_models.dart';

enum DietaryPreference {
  vegetarian('vegetarian', 'Vegetarian'),
  vegan('vegan', 'Vegan'),
  glutenAware('gluten_aware', 'Gluten-aware'),
  dairyAware('dairy_aware', 'Dairy-aware'),
  nutAware('nut_aware', 'Nut-aware');

  const DietaryPreference(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class CustomerPreferenceSnapshot {
  CustomerPreferenceSnapshot({
    Set<DietaryPreference> dietaryPreferences = const {},
    this.updatedAt,
  }) : dietaryPreferences = Set.unmodifiable(dietaryPreferences);

  final Set<DietaryPreference> dietaryPreferences;
  final DateTime? updatedAt;
}

final class CustomerPreferenceDraft {
  CustomerPreferenceDraft(Set<DietaryPreference> preferences)
    : dietaryPreferences = Set.unmodifiable(preferences);

  final Set<DietaryPreference> dietaryPreferences;

  Map<String, Object?> toJson() => {
    'dietaryPreferences': dietaryPreferences
        .map((preference) => preference.wireName)
        .toList(growable: false),
  };
}

final class NutritionDisclosure {
  NutritionDisclosure({
    required this.itemName,
    Map<String, String> nutritionValues = const {},
    this.allergenInformation,
    List<String> preferenceMatches = const [],
  }) : nutritionValues = Map.unmodifiable(nutritionValues),
       preferenceMatches = List.unmodifiable(preferenceMatches);

  final String itemName;
  final Map<String, String> nutritionValues;
  final String? allergenInformation;
  final List<String> preferenceMatches;

  bool get hasNutrition => nutritionValues.isNotEmpty;
  bool get hasAllergenInformation =>
      allergenInformation != null && allergenInformation!.trim().isNotEmpty;
}

final class AccountOrderSummary {
  AccountOrderSummary({
    required this.id,
    required this.locationName,
    required this.placedAt,
    required this.statusLabel,
    required this.total,
    List<String> itemNames = const [],
  }) : itemNames = List.unmodifiable(itemNames);

  final String id;
  final String locationName;
  final DateTime placedAt;
  final String statusLabel;
  final MenuMoney total;
  final List<String> itemNames;
}

final class RewardOffer {
  const RewardOffer({
    required this.id,
    required this.name,
    required this.description,
    required this.pointsCost,
    required this.eligible,
    this.ineligibilityReason,
    this.expiresAt,
  }) : assert(pointsCost >= 0);

  final String id;
  final String name;
  final String description;
  final int pointsCost;
  final bool eligible;
  final String? ineligibilityReason;
  final DateTime? expiresAt;
}

final class RewardAccountSnapshot {
  RewardAccountSnapshot({
    required this.pointsBalance,
    required this.enrolled,
    List<RewardOffer> offers = const [],
  }) : assert(pointsBalance >= 0),
       offers = List.unmodifiable(offers);

  final int pointsBalance;
  final bool enrolled;
  final List<RewardOffer> offers;
}

/// Server-calculated order amounts after a reward is applied.
///
/// Checkout must display [total] directly instead of recalculating the reward
/// value on the device.
final class RewardAdjustedOrderSummary {
  const RewardAdjustedOrderSummary({
    required this.orderId,
    required this.subtotal,
    required this.rewardDiscount,
    required this.total,
    required this.appliedRewardId,
  });

  final String orderId;
  final MenuMoney subtotal;
  final MenuMoney rewardDiscount;
  final MenuMoney total;
  final String appliedRewardId;
}
