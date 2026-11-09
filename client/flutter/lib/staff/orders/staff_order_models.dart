import '../../customer/menu/menu_models.dart';

enum StaffFulfillmentMethod {
  pickup('pickup', 'Pickup'),
  delivery('delivery', 'Delivery'),
  dineIn('dine_in', 'Dine in');

  const StaffFulfillmentMethod(this.wireName, this.label);

  final String wireName;
  final String label;

  static StaffFulfillmentMethod fromWireName(String value) {
    return values.firstWhere(
      (method) => method.wireName == value,
      orElse: () => throw FormatException('Unknown fulfillment method: $value'),
    );
  }
}

enum StaffOrderSource {
  phone('phone', 'Phone'),
  inPerson('in_person', 'In person');

  const StaffOrderSource(this.wireName, this.label);

  final String wireName;
  final String label;
}

enum StaffOrderStatus {
  pendingPayment('pending_payment', 'Payment pending'),
  accepted('accepted', 'Accepted'),
  preparing('preparing', 'Preparing'),
  readyForPickup('ready_for_pickup', 'Ready for pickup'),
  outForDelivery('out_for_delivery', 'Out for delivery'),
  fulfilled('fulfilled', 'Fulfilled'),
  cancelled('cancelled', 'Cancelled');

  const StaffOrderStatus(this.wireName, this.label);

  final String wireName;
  final String label;

  bool get isTerminal => this == fulfilled || this == cancelled;

  static StaffOrderStatus fromWireName(String value) {
    return values.firstWhere(
      (status) => status.wireName == value,
      orElse: () => throw FormatException('Unknown order status: $value'),
    );
  }
}

extension StaffOrderTransitions on StaffOrderStatus {
  List<StaffOrderStatus> nextStatusesFor(StaffFulfillmentMethod method) {
    return switch (this) {
      StaffOrderStatus.pendingPayment => const [],
      StaffOrderStatus.accepted => const [
        StaffOrderStatus.preparing,
        StaffOrderStatus.cancelled,
      ],
      StaffOrderStatus.preparing => [
        switch (method) {
          StaffFulfillmentMethod.pickup => StaffOrderStatus.readyForPickup,
          StaffFulfillmentMethod.delivery => StaffOrderStatus.outForDelivery,
          StaffFulfillmentMethod.dineIn => StaffOrderStatus.fulfilled,
        },
        StaffOrderStatus.cancelled,
      ],
      StaffOrderStatus.readyForPickup || StaffOrderStatus.outForDelivery =>
        const [StaffOrderStatus.fulfilled, StaffOrderStatus.cancelled],
      StaffOrderStatus.fulfilled || StaffOrderStatus.cancelled => const [],
    };
  }
}

final class StaffOrderLine {
  const StaffOrderLine({
    required this.menuItemId,
    required this.name,
    required this.quantity,
    this.optionIds = const [],
    this.optionLabels = const [],
    this.notes,
    this.lineTotal,
  }) : assert(quantity > 0 && quantity <= 50);

  final String menuItemId;
  final String name;
  final int quantity;
  final List<String> optionIds;
  final List<String> optionLabels;
  final String? notes;
  final MenuMoney? lineTotal;

  Map<String, Object?> toInputJson() => {
    'menuItemId': menuItemId,
    'quantity': quantity,
    if (optionIds.isNotEmpty) 'optionIds': optionIds,
    if (notes?.trim().isNotEmpty == true) 'notes': notes!.trim(),
  };
}

final class StaffQueueOrder {
  const StaffQueueOrder({
    required this.id,
    required this.locationId,
    required this.fulfillmentMethod,
    required this.status,
    required this.lines,
    required this.total,
    required this.updatedAt,
    this.estimatedFulfillmentAt,
    this.tableLabel,
  });

  final String id;
  final String locationId;
  final StaffFulfillmentMethod fulfillmentMethod;
  final StaffOrderStatus status;
  final List<StaffOrderLine> lines;
  final MenuMoney total;
  final DateTime updatedAt;
  final DateTime? estimatedFulfillmentAt;
  final String? tableLabel;

  String get shortId => id.length <= 8 ? id : id.substring(0, 8);
}

final class StaffStatusUpdateDraft {
  const StaffStatusUpdateDraft({
    required this.status,
    this.estimatedFulfillmentAt,
  });

  final StaffOrderStatus status;
  final DateTime? estimatedFulfillmentAt;

  Map<String, Object?> toJson() => {
    'status': status.wireName,
    'estimatedFulfillmentAt': estimatedFulfillmentAt?.toUtc().toIso8601String(),
  };
}

final class StaffEnteredOrderDraft {
  StaffEnteredOrderDraft({
    required this.locationId,
    required this.source,
    required this.fulfillmentMethod,
    required List<StaffOrderLine> lines,
  }) : lines = List.unmodifiable(lines) {
    if (locationId.trim().isEmpty) {
      throw ArgumentError.value(locationId, 'locationId', 'must not be empty');
    }
    if (lines.isEmpty) {
      throw ArgumentError.value(lines, 'lines', 'must not be empty');
    }
  }

  final String locationId;
  final StaffOrderSource source;
  final StaffFulfillmentMethod fulfillmentMethod;
  final List<StaffOrderLine> lines;

  Map<String, Object?> toJson() => {
    'locationId': locationId,
    'source': source.wireName,
    'fulfillmentMethod': fulfillmentMethod.wireName,
    'items': lines.map((line) => line.toInputJson()).toList(growable: false),
  };
}
