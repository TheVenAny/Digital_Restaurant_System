import '../../shared/data/rest_client.dart';
import 'inventory_models.dart';

abstract interface class InventoryGateway {
  Future<List<InventoryBalanceSnapshot>> loadInventory(String locationId);

  Future<InventoryBalanceSnapshot> adjustInventory({
    required String locationId,
    required String ingredientId,
    required InventoryAdjustmentDraft adjustment,
  });
}

/// REST integration for manager inventory adjustments.
final class InventoryApi implements InventoryGateway {
  const InventoryApi(this._client);

  final RestClient _client;

  @override
  Future<List<InventoryBalanceSnapshot>> loadInventory(
    String locationId,
  ) async {
    try {
      final response = await _client.get<List<InventoryBalanceSnapshot>>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/inventory',
        decode: (json) {
          if (json is! List) throw const FormatException('Expected a list');
          return json
              .map((item) => _decodeBalance(_object(item, 'inventory balance')))
              .where((balance) => balance.locationId == locationId)
              .toList(growable: false);
        },
      );
      return response.data;
    } on ApiHttpException catch (error) {
      if (error.statusCode == 401 || error.statusCode == 403) {
        throw InventoryAccessDeniedException(error.message);
      }
      rethrow;
    }
  }

  @override
  Future<InventoryBalanceSnapshot> adjustInventory({
    required String locationId,
    required String ingredientId,
    required InventoryAdjustmentDraft adjustment,
  }) async {
    try {
      final response = await _client.patch<InventoryBalanceSnapshot>(
        '/manager/locations/${Uri.encodeComponent(locationId)}/inventory/'
        '${Uri.encodeComponent(ingredientId)}',
        body: adjustment.toJson(),
        decode: (json) => _decodeBalance(_object(json, 'inventory balance')),
      );
      final balance = response.data;
      if (balance.locationId != locationId ||
          balance.ingredientId != ingredientId) {
        throw const FormatException(
          'Inventory response did not match the requested location and item',
        );
      }
      return balance;
    } on ApiHttpException catch (error) {
      if (error.statusCode == 401 || error.statusCode == 403) {
        throw InventoryAccessDeniedException(error.message);
      }
      rethrow;
    }
  }

  static InventoryBalanceSnapshot _decodeBalance(Map<String, Object?> json) {
    return InventoryBalanceSnapshot(
      ingredientId: _string(json, 'ingredientId'),
      ingredientName: _string(json, 'ingredientName'),
      locationId: _string(json, 'locationId'),
      locationName: _string(json, 'locationName'),
      quantity: _number(json, 'quantity'),
      unit: _string(json, 'unit'),
      lowStockThreshold: _nonNegativeNumber(json, 'lowStockThreshold'),
      updatedAt: _dateTime(json, 'updatedAt'),
    );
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

  static double _number(Map<String, Object?> json, String key) {
    final value = json[key];
    if (value is! num) throw FormatException('Invalid $key');
    return value.toDouble();
  }

  static double _nonNegativeNumber(Map<String, Object?> json, String key) {
    final value = _number(json, key);
    if (value < 0) throw FormatException('Invalid $key');
    return value;
  }

  static DateTime _dateTime(Map<String, Object?> json, String key) {
    final value = json[key];
    if (value is! String) throw FormatException('Invalid $key');
    final parsed = DateTime.tryParse(value);
    if (parsed == null) throw FormatException('Invalid $key');
    return parsed.toUtc();
  }
}

final class InventoryAccessDeniedException implements Exception {
  const InventoryAccessDeniedException(this.message);

  final String message;

  @override
  String toString() => 'InventoryAccessDeniedException: $message';
}
