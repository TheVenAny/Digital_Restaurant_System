import '../../shared/data/rest_client.dart';
import '../menu/menu_models.dart';
import 'account_models.dart';

abstract interface class CustomerAccountGateway {
  Future<CustomerPreferenceSnapshot> loadPreferences();
  Future<CustomerPreferenceSnapshot> savePreferences(
    CustomerPreferenceDraft preferences,
  );
  Future<List<AccountOrderSummary>> loadOrderHistory();
  Future<RewardAccountSnapshot> loadRewards();
  Future<RewardAdjustedOrderSummary> applyReward({
    required String orderId,
    required String rewardId,
  });
}

/// REST integration for account preferences, history, and checkout rewards.
final class CustomerAccountApi implements CustomerAccountGateway {
  const CustomerAccountApi(this._client);

  final RestClient _client;

  @override
  Future<CustomerPreferenceSnapshot> loadPreferences() async {
    final response = await _client.get<CustomerPreferenceSnapshot>(
      '/customers/me/preferences',
      decode: (json) => _decodePreferences(_object(json, 'preferences')),
    );
    return response.data;
  }

  @override
  Future<CustomerPreferenceSnapshot> savePreferences(
    CustomerPreferenceDraft preferences,
  ) async {
    final response = await _client.put<CustomerPreferenceSnapshot>(
      '/customers/me/preferences',
      body: preferences.toJson(),
      decode: (json) => _decodePreferences(_object(json, 'preferences')),
    );
    return response.data;
  }

  @override
  Future<List<AccountOrderSummary>> loadOrderHistory() async {
    final response = await _client.get<List<AccountOrderSummary>>(
      '/customers/me/orders',
      decode: (json) {
        if (json is! List) throw const FormatException('Invalid order history');
        return json
            .map((value) => _decodeOrder(_object(value, 'order')))
            .toList(growable: false);
      },
    );
    return response.data;
  }

  @override
  Future<RewardAccountSnapshot> loadRewards() async {
    final response = await _client.get<RewardAccountSnapshot>(
      '/customers/me/rewards',
      decode: (json) => _decodeRewards(_object(json, 'rewards')),
    );
    return response.data;
  }

  @override
  Future<RewardAdjustedOrderSummary> applyReward({
    required String orderId,
    required String rewardId,
  }) async {
    final response = await _client.put<RewardAdjustedOrderSummary>(
      '/orders/${Uri.encodeComponent(orderId)}/rewards',
      body: {'rewardId': rewardId},
      decode: (json) =>
          _decodeRewardSummary(_object(json, 'reward-adjusted order')),
    );
    final summary = response.data;
    if (summary.orderId != orderId || summary.appliedRewardId != rewardId) {
      throw const FormatException(
        'Reward response did not match the requested order and reward',
      );
    }
    return summary;
  }

  static CustomerPreferenceSnapshot _decodePreferences(
    Map<String, Object?> json,
  ) {
    final values = json['dietaryPreferences'];
    if (values is! List) {
      throw const FormatException('Invalid dietary preferences');
    }
    return CustomerPreferenceSnapshot(
      dietaryPreferences: values.map((value) {
        if (value is! String) {
          throw const FormatException('Invalid dietary preference');
        }
        return DietaryPreference.values.firstWhere(
          (preference) => preference.wireName == value,
          orElse: () =>
              throw FormatException('Unknown dietary preference: $value'),
        );
      }).toSet(),
      updatedAt: _optionalDateTime(json['updatedAt'], 'updatedAt'),
    );
  }

  static AccountOrderSummary _decodeOrder(Map<String, Object?> json) {
    final rawItems = json['items'];
    if (rawItems is! List) throw const FormatException('Invalid order items');
    return AccountOrderSummary(
      id: _string(json, 'id'),
      locationName: _string(json, 'locationName'),
      placedAt: _dateTime(json, 'placedAt'),
      statusLabel: _string(json, 'status'),
      total: _money(json, 'total'),
      itemNames: rawItems
          .map((value) {
            final item = _object(value, 'order item');
            return _string(item, 'name');
          })
          .toList(growable: false),
    );
  }

  static RewardAdjustedOrderSummary _decodeRewardSummary(
    Map<String, Object?> json,
  ) {
    final summary = RewardAdjustedOrderSummary(
      orderId: _string(json, 'id'),
      subtotal: _money(json, 'subtotal'),
      rewardDiscount: _money(json, 'rewardDiscount'),
      total: _money(json, 'total'),
      appliedRewardId: _string(json, 'appliedRewardId'),
    );
    final currencies = {
      summary.subtotal.currency,
      summary.rewardDiscount.currency,
      summary.total.currency,
    };
    if (currencies.length != 1 ||
        summary.total.amountMinor > summary.subtotal.amountMinor) {
      throw const FormatException('Invalid reward-adjusted checkout totals');
    }
    return summary;
  }

  static RewardAccountSnapshot _decodeRewards(Map<String, Object?> json) {
    final points = json['pointsBalance'];
    final enrolled = json['enrolled'];
    final offers = json['offers'];
    if (points is! int || points < 0 || enrolled is! bool || offers is! List) {
      throw const FormatException('Invalid reward account');
    }
    return RewardAccountSnapshot(
      pointsBalance: points,
      enrolled: enrolled,
      offers: offers
          .map((value) {
            final offer = _object(value, 'reward offer');
            final pointsCost = offer['pointsCost'];
            final eligible = offer['eligible'];
            if (pointsCost is! int || pointsCost < 0 || eligible is! bool) {
              throw const FormatException('Invalid reward offer');
            }
            return RewardOffer(
              id: _string(offer, 'id'),
              name: _string(offer, 'name'),
              description: offer['description'] is String
                  ? offer['description']! as String
                  : '',
              pointsCost: pointsCost,
              eligible: eligible,
              ineligibilityReason: offer['ineligibilityReason'] as String?,
              expiresAt: _optionalDateTime(offer['expiresAt'], 'expiresAt'),
            );
          })
          .toList(growable: false),
    );
  }

  static MenuMoney _money(Map<String, Object?> json, String key) {
    return MenuMoney.fromJson(_object(json[key], key));
  }

  static Map<String, Object?> _object(Object? value, String label) {
    if (value is! Map) throw FormatException('Invalid $label');
    return Map<String, Object?>.from(value);
  }

  static String _string(Map<String, Object?> json, String key) {
    final value = json[key];
    if (value is! String || value.isEmpty) {
      throw FormatException('Invalid $key');
    }
    return value;
  }

  static DateTime _dateTime(Map<String, Object?> json, String key) {
    final parsed = _optionalDateTime(json[key], key);
    if (parsed == null) throw FormatException('Invalid $key');
    return parsed;
  }

  static DateTime? _optionalDateTime(Object? value, String key) {
    if (value == null) return null;
    if (value is! String) throw FormatException('Invalid $key');
    final parsed = DateTime.tryParse(value);
    if (parsed == null) throw FormatException('Invalid $key');
    return parsed.toUtc();
  }
}
