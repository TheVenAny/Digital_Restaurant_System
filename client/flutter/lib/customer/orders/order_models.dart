import '../menu/menu_models.dart';

enum CustomerOrderStatus {
  pendingPayment('pending_payment', 'Payment pending'),
  accepted('accepted', 'Accepted'),
  preparing('preparing', 'Preparing'),
  readyForPickup('ready_for_pickup', 'Ready for pickup'),
  outForDelivery('out_for_delivery', 'Out for delivery'),
  fulfilled('fulfilled', 'Fulfilled'),
  cancelled('cancelled', 'Cancelled');

  const CustomerOrderStatus(this.wireName, this.label);

  final String wireName;
  final String label;

  static CustomerOrderStatus fromWireName(String value) {
    return values.firstWhere(
      (status) => status.wireName == value,
      orElse: () => throw FormatException('Unknown order status: $value'),
    );
  }
}

enum CustomerPaymentStatus {
  requiresAction('requires_action', 'Action required'),
  authorized('authorized', 'Authorized'),
  paid('paid', 'Paid'),
  failed('failed', 'Failed'),
  refunded('refunded', 'Refunded');

  const CustomerPaymentStatus(this.wireName, this.label);

  final String wireName;
  final String label;

  static CustomerPaymentStatus fromWireName(String value) {
    return values.firstWhere(
      (status) => status.wireName == value,
      orElse: () => throw FormatException('Unknown payment status: $value'),
    );
  }
}

enum TrackedFulfillmentMethod {
  pickup('pickup', 'Pickup'),
  delivery('delivery', 'Delivery'),
  dineIn('dine_in', 'Dine in');

  const TrackedFulfillmentMethod(this.wireName, this.label);

  final String wireName;
  final String label;

  static TrackedFulfillmentMethod fromWireName(String value) {
    return values.firstWhere(
      (method) => method.wireName == value,
      orElse: () => throw FormatException('Unknown fulfillment method: $value'),
    );
  }
}

/// Secret guest capability used by T023 when requesting a private order.
///
/// The token is deliberately omitted from [toString] so diagnostics do not
/// accidentally expose it.
final class PrivateOrderAccess {
  factory PrivateOrderAccess({
    required String orderId,
    required String trackingAccessToken,
  }) {
    if (orderId.isEmpty || trackingAccessToken.isEmpty) {
      throw ArgumentError('Order ID and private access token are required');
    }
    return PrivateOrderAccess._(
      orderId: orderId,
      trackingAccessToken: trackingAccessToken,
    );
  }

  factory PrivateOrderAccess.fromJson(Map<String, Object?> json) {
    final orderId = json['orderId'];
    final trackingAccessToken = json['trackingAccessToken'];
    if (orderId is! String || trackingAccessToken is! String) {
      throw const FormatException('Invalid private order access payload');
    }
    return PrivateOrderAccess(
      orderId: orderId,
      trackingAccessToken: trackingAccessToken,
    );
  }

  const PrivateOrderAccess._({
    required this.orderId,
    required this.trackingAccessToken,
  });

  final String orderId;
  final String trackingAccessToken;

  @override
  String toString() =>
      'PrivateOrderAccess(orderId: $orderId, token: <redacted>)';
}

final class TrackedOrderLine {
  const TrackedOrderLine({
    required this.menuItemId,
    required this.quantity,
    this.name,
  });

  final String menuItemId;
  final int quantity;
  final String? name;

  String get displayName =>
      name?.trim().isNotEmpty == true ? name! : 'Menu item $menuItemId';
}

/// Customer-facing state from authorized `GET /orders/{orderId}`.
final class OrderTrackingViewData {
  const OrderTrackingViewData({
    required this.id,
    required this.locationId,
    required this.locationName,
    required this.fulfillmentMethod,
    required this.status,
    required this.items,
    required this.total,
    required this.updatedAt,
    this.paymentStatus,
    this.estimatedFulfillmentAt,
  });

  factory OrderTrackingViewData.fromJson(Map<String, Object?> json) {
    final id = json['id'];
    final locationId = json['locationId'];
    final fulfillmentMethod = json['fulfillmentMethod'];
    final status = json['status'];
    final items = json['items'];
    final total = json['total'];
    final updatedAt = json['updatedAt'];
    if (id is! String ||
        id.isEmpty ||
        locationId is! String ||
        fulfillmentMethod is! String ||
        status is! String ||
        items is! List ||
        total is! Map ||
        updatedAt is! String) {
      throw const FormatException('Invalid tracked order');
    }

    final parsedUpdatedAt = DateTime.tryParse(updatedAt)?.toUtc();
    if (parsedUpdatedAt == null) {
      throw const FormatException('Invalid order update timestamp');
    }
    final estimateValue = json['estimatedFulfillmentAt'];
    final estimate = estimateValue is String
        ? DateTime.tryParse(estimateValue)?.toUtc()
        : null;
    if (estimateValue != null && estimate == null) {
      throw const FormatException('Invalid fulfillment estimate');
    }
    final paymentStatusValue = json['paymentStatus'];

    return OrderTrackingViewData(
      id: id,
      locationId: locationId,
      locationName: json['locationName'] is String
          ? json['locationName']! as String
          : locationId,
      fulfillmentMethod: TrackedFulfillmentMethod.fromWireName(
        fulfillmentMethod,
      ),
      status: CustomerOrderStatus.fromWireName(status),
      paymentStatus: paymentStatusValue is String
          ? CustomerPaymentStatus.fromWireName(paymentStatusValue)
          : null,
      items: items
          .map((rawLine) {
            final line = Map<String, Object?>.from(rawLine as Map);
            final menuItemId = line['menuItemId'];
            final quantity = line['quantity'];
            if (menuItemId is! String || quantity is! int || quantity < 1) {
              throw const FormatException('Invalid tracked order line');
            }
            return TrackedOrderLine(
              menuItemId: menuItemId,
              quantity: quantity,
              name: line['name'] as String?,
            );
          })
          .toList(growable: false),
      total: MenuMoney.fromJson(Map<String, Object?>.from(total)),
      estimatedFulfillmentAt: estimate,
      updatedAt: parsedUpdatedAt,
    );
  }

  final String id;
  final String locationId;
  final String locationName;
  final TrackedFulfillmentMethod fulfillmentMethod;
  final CustomerOrderStatus status;
  final CustomerPaymentStatus? paymentStatus;
  final List<TrackedOrderLine> items;
  final MenuMoney total;
  final DateTime? estimatedFulfillmentAt;
  final DateTime updatedAt;
}
