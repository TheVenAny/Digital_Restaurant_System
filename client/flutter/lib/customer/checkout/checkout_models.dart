import '../menu/menu_models.dart';

enum CheckoutFulfillmentMethod {
  pickup('pickup', 'Pickup'),
  delivery('delivery', 'Delivery');

  const CheckoutFulfillmentMethod(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class CheckoutLine {
  const CheckoutLine({
    required this.menuItemId,
    required this.name,
    required this.quantity,
    required this.lineTotal,
    this.selectedOptions = const [],
    this.notes,
  }) : assert(quantity > 0);

  final String menuItemId;
  final String name;
  final int quantity;
  final MenuMoney lineTotal;
  final List<String> selectedOptions;
  final String? notes;
}

/// Server-calculated totals displayed before hosted payment begins.
final class CheckoutTotals {
  const CheckoutTotals({
    required this.subtotal,
    required this.tax,
    required this.fees,
    required this.total,
    this.discount,
  });

  final MenuMoney subtotal;
  final MenuMoney tax;
  final MenuMoney fees;
  final MenuMoney total;
  final MenuMoney? discount;
}

final class CheckoutViewData {
  const CheckoutViewData({
    required this.locationId,
    required this.locationName,
    required this.fulfillmentMethod,
    required this.lines,
    required this.totals,
    this.requestedFulfillmentAt,
    this.deliveryAddress,
    this.validationMessage,
  });

  final String locationId;
  final String locationName;
  final CheckoutFulfillmentMethod fulfillmentMethod;
  final List<CheckoutLine> lines;
  final CheckoutTotals totals;
  final DateTime? requestedFulfillmentAt;
  final String? deliveryAddress;

  /// A current server-side availability or validation problem.
  final String? validationMessage;

  bool get canStartPayment => lines.isNotEmpty && validationMessage == null;
}

enum HostedPaymentState {
  requiresAction,
  verifying,
  paid,
  failed,
  cancelled,
  unknown,
}

/// Customer-safe state returned around a hosted payment handoff.
final class HostedPaymentViewData {
  const HostedPaymentViewData({
    required this.orderId,
    required this.state,
    this.redirectUri,
    this.detail,
  });

  final String orderId;
  final HostedPaymentState state;
  final Uri? redirectUri;
  final String? detail;
}
