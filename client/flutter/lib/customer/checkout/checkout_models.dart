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

  factory CheckoutLine.fromJson(Map<String, Object?> json) {
    final menuItemId = json['menuItemId'];
    final name = json['name'];
    final quantity = json['quantity'];
    final lineTotal = json['lineTotal'];
    final selectedOptions = json['selectedOptions'];
    if (menuItemId is! String ||
        menuItemId.isEmpty ||
        name is! String ||
        quantity is! int ||
        quantity < 1 ||
        lineTotal is! Map) {
      throw const FormatException('Invalid checkout line');
    }
    return CheckoutLine(
      menuItemId: menuItemId,
      name: name,
      quantity: quantity,
      lineTotal: MenuMoney.fromJson(Map<String, Object?>.from(lineTotal)),
      selectedOptions: selectedOptions is List
          ? selectedOptions.whereType<String>().toList(growable: false)
          : const [],
      notes: json['notes'] as String?,
    );
  }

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

  factory CheckoutTotals.fromJson(Map<String, Object?> json) {
    final subtotal = json['subtotal'];
    final tax = json['tax'];
    final fees = json['fees'];
    final total = json['total'];
    if (subtotal is! Map || tax is! Map || fees is! Map || total is! Map) {
      throw const FormatException('Invalid checkout totals');
    }
    final discount = json['discount'];
    return CheckoutTotals(
      subtotal: MenuMoney.fromJson(Map<String, Object?>.from(subtotal)),
      tax: MenuMoney.fromJson(Map<String, Object?>.from(tax)),
      fees: MenuMoney.fromJson(Map<String, Object?>.from(fees)),
      total: MenuMoney.fromJson(Map<String, Object?>.from(total)),
      discount: discount is Map
          ? MenuMoney.fromJson(Map<String, Object?>.from(discount))
          : null,
    );
  }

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

  factory CheckoutViewData.fromJson(Map<String, Object?> json) {
    final locationId = json['locationId'];
    final locationName = json['locationName'];
    final fulfillmentMethod = json['fulfillmentMethod'];
    final lines = json['lines'];
    final totals = json['totals'];
    if (locationId is! String ||
        locationName is! String ||
        fulfillmentMethod is! String ||
        lines is! List ||
        totals is! Map) {
      throw const FormatException('Invalid checkout payload');
    }
    final requestedAt = json['requestedFulfillmentAt'];
    final deliveryAddress = json['deliveryAddress'];
    final validationMessage = json['validationMessage'];
    return CheckoutViewData(
      locationId: locationId,
      locationName: locationName,
      fulfillmentMethod: CheckoutFulfillmentMethod.values.firstWhere(
        (method) => method.wireName == fulfillmentMethod,
        orElse: () => throw const FormatException('Unknown fulfillment method'),
      ),
      lines: lines
          .map(
            (line) =>
                CheckoutLine.fromJson(Map<String, Object?>.from(line as Map)),
          )
          .toList(growable: false),
      totals: CheckoutTotals.fromJson(Map<String, Object?>.from(totals)),
      requestedFulfillmentAt: requestedAt is String
          ? DateTime.tryParse(requestedAt)?.toUtc()
          : null,
      deliveryAddress: deliveryAddress is String ? deliveryAddress : null,
      validationMessage: validationMessage is String ? validationMessage : null,
    );
  }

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
  unknown;

  static HostedPaymentState fromWireName(String value) {
    return switch (value) {
      'requires_action' ||
      'requiresAction' => HostedPaymentState.requiresAction,
      'verifying' => HostedPaymentState.verifying,
      'paid' => HostedPaymentState.paid,
      'failed' => HostedPaymentState.failed,
      'cancelled' => HostedPaymentState.cancelled,
      _ => HostedPaymentState.unknown,
    };
  }
}

/// Customer-safe state returned around a hosted payment handoff.
final class HostedPaymentViewData {
  const HostedPaymentViewData({
    required this.orderId,
    required this.state,
    this.redirectUri,
    this.localTestCheckout = false,
    this.detail,
    this.trackingAccessToken,
  });

  factory HostedPaymentViewData.fromJson(Map<String, Object?> json) {
    final orderId = json['orderId'];
    final state = json['state'];
    final redirectUri = json['redirectUri'];
    final detail = json['detail'];
    final trackingAccessToken = json['trackingAccessToken'];
    if (orderId is! String || orderId.isEmpty || state is! String) {
      throw const FormatException('Invalid hosted payment payload');
    }
    return HostedPaymentViewData(
      orderId: orderId,
      state: HostedPaymentState.fromWireName(state),
      redirectUri: redirectUri is String ? Uri.tryParse(redirectUri) : null,
      detail: detail is String ? detail : null,
      trackingAccessToken: trackingAccessToken is String
          ? trackingAccessToken
          : null,
    );
  }

  final String orderId;
  final HostedPaymentState state;
  final Uri? redirectUri;
  final bool localTestCheckout;
  final String? detail;

  /// Private token granting guest access to track the order.
  final String? trackingAccessToken;
}
