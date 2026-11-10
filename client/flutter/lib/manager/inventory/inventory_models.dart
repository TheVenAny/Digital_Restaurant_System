enum InventoryMovementReason {
  receipt('receipt', 'Received stock'),
  adjustment('adjustment', 'Manual adjustment'),
  waste('waste', 'Waste');

  const InventoryMovementReason(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class InventoryBalanceSnapshot {
  const InventoryBalanceSnapshot({
    required this.ingredientId,
    required this.ingredientName,
    required this.locationId,
    required this.locationName,
    required this.quantity,
    required this.unit,
    required this.lowStockThreshold,
    required this.updatedAt,
  }) : assert(quantity >= 0),
       assert(lowStockThreshold >= 0);

  final String ingredientId;
  final String ingredientName;
  final String locationId;
  final String locationName;
  final double quantity;
  final String unit;
  final double lowStockThreshold;
  final DateTime updatedAt;

  bool get isLowStock => quantity < lowStockThreshold;
  bool get isOutOfStock => quantity == 0;

  String get formattedQuantity => '${_formatNumber(quantity)} $unit';
  String get formattedThreshold => '${_formatNumber(lowStockThreshold)} $unit';

  static String _formatNumber(double value) {
    return value == value.roundToDouble()
        ? value.toInt().toString()
        : value.toStringAsFixed(2);
  }
}

final class InventoryAdjustmentDraft {
  InventoryAdjustmentDraft({
    this.quantityDelta,
    this.lowStockThreshold,
    this.reason = InventoryMovementReason.adjustment,
  }) {
    if (quantityDelta == null && lowStockThreshold == null) {
      throw ArgumentError(
        'A quantity change or low-stock threshold is required.',
      );
    }
    if (lowStockThreshold != null && lowStockThreshold! < 0) {
      throw ArgumentError.value(
        lowStockThreshold,
        'lowStockThreshold',
        'must not be negative',
      );
    }
  }

  final double? quantityDelta;
  final double? lowStockThreshold;
  final InventoryMovementReason reason;

  Map<String, Object?> toJson() => {
    if (quantityDelta != null) 'quantityDelta': quantityDelta,
    if (lowStockThreshold != null) 'lowStockThreshold': lowStockThreshold,
    if (quantityDelta != null) 'reason': reason.wireName,
  };
}
