import '../menu/menu_models.dart';
import '../../shared/data/api_models.dart';

enum DiningTableState { active, inactive, noServiceAssignment }

final class DiningTableSession {
  const DiningTableSession({
    required this.tableId,
    required this.tableLabel,
    required this.locationName,
    required this.state,
    this.contactInstructions = 'Please speak with a staff member for help.',
  });

  final String tableId;
  final String tableLabel;
  final String locationName;
  final DiningTableState state;
  final String contactInstructions;

  bool get canUseDigitalService => state == DiningTableState.active;

  String get issueTitle => switch (state) {
    DiningTableState.active => '',
    DiningTableState.inactive => 'This table is not active',
    DiningTableState.noServiceAssignment => 'No server is assigned yet',
  };

  String get issueMessage => switch (state) {
    DiningTableState.active => '',
    DiningTableState.inactive =>
      'Digital ordering and service requests are unavailable for this table.',
    DiningTableState.noServiceAssignment =>
      'Digital ordering and assistance requests cannot start until service is assigned.',
  };
}

final class DiningCartLine {
  const DiningCartLine({
    required this.menuItemId,
    required this.name,
    required this.quantity,
    required this.lineTotal,
    this.selectedOptionIds = const [],
    this.selectedOptionLabels = const [],
    this.notes,
  }) : assert(quantity > 0);

  final String menuItemId;
  final String name;
  final int quantity;
  final MenuMoney lineTotal;
  final List<String> selectedOptionIds;
  final List<String> selectedOptionLabels;
  final String? notes;
}

enum DiningServiceRequestType {
  server('server', 'Server assistance'),
  bill('bill', 'Help with the bill'),
  other('other', 'Something else');

  const DiningServiceRequestType(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class DiningServiceRequestDraft {
  DiningServiceRequestDraft({required this.type, String? note})
    : note = note?.trim() {
    if ((this.note?.length ?? 0) > 500) {
      throw ArgumentError.value(note, 'note', 'must be 500 characters or less');
    }
  }

  final DiningServiceRequestType type;
  final String? note;
}

final class DiningBillLine {
  const DiningBillLine({
    required this.name,
    required this.quantity,
    required this.lineTotal,
  }) : assert(quantity > 0);

  factory DiningBillLine.fromJson(JsonObject json) {
    final name = json['name'];
    final quantity = json['quantity'];
    final lineTotal = json['lineTotal'];
    if (name is! String ||
        quantity is! int ||
        quantity < 1 ||
        lineTotal is! Map) {
      throw const FormatException('Invalid table bill line');
    }
    return DiningBillLine(
      name: name,
      quantity: quantity,
      lineTotal: MenuMoney.fromJson(Map<String, Object?>.from(lineTotal)),
    );
  }

  final String name;
  final int quantity;
  final MenuMoney lineTotal;
}

final class DiningBill {
  const DiningBill({
    required this.tableId,
    required this.lines,
    required this.subtotal,
    required this.tax,
    required this.amountDueBeforeTip,
    this.settled = false,
  });

  final String tableId;
  final List<DiningBillLine> lines;
  final MenuMoney subtotal;
  final MenuMoney tax;
  final MenuMoney amountDueBeforeTip;
  final bool settled;

  factory DiningBill.fromJson(JsonObject json) {
    final tableId = json['tableId'];
    final lines = json['lines'];
    final subtotal = json['subtotal'];
    final tax = json['tax'];
    final amountDueBeforeTip = json['amountDueBeforeTip'];
    if (tableId is! String ||
        tableId.isEmpty ||
        lines is! List ||
        subtotal is! Map ||
        tax is! Map ||
        amountDueBeforeTip is! Map) {
      throw const FormatException('Invalid table bill');
    }
    return DiningBill(
      tableId: tableId,
      lines: lines
          .map(
            (line) =>
                DiningBillLine.fromJson(Map<String, Object?>.from(line as Map)),
          )
          .toList(growable: false),
      subtotal: MenuMoney.fromJson(Map<String, Object?>.from(subtotal)),
      tax: MenuMoney.fromJson(Map<String, Object?>.from(tax)),
      amountDueBeforeTip: MenuMoney.fromJson(
        Map<String, Object?>.from(amountDueBeforeTip),
      ),
      settled: json['settled'] == true,
    );
  }

  MenuMoney tipForPercent(int percent) {
    if (percent < 0) {
      throw ArgumentError.value(percent, 'percent', 'must not be negative');
    }
    return MenuMoney(
      amountMinor: (subtotal.amountMinor * percent / 100).round(),
      currency: subtotal.currency,
    );
  }

  MenuMoney totalWithTip(MenuMoney tip) {
    if (tip.currency != amountDueBeforeTip.currency) {
      throw ArgumentError('Tip currency must match the bill currency');
    }
    return MenuMoney(
      amountMinor: amountDueBeforeTip.amountMinor + tip.amountMinor,
      currency: amountDueBeforeTip.currency,
    );
  }
}

final class DiningServiceRequest {
  const DiningServiceRequest({
    required this.id,
    required this.tableId,
    required this.type,
    required this.status,
    this.note,
  });

  factory DiningServiceRequest.fromJson(JsonObject json) {
    final id = json['id'];
    final tableId = json['tableId'];
    final type = json['requestType'];
    final status = json['status'];
    if (id is! String ||
        id.isEmpty ||
        tableId is! String ||
        type is! String ||
        status is! String) {
      throw const FormatException('Invalid dining service request');
    }
    return DiningServiceRequest(
      id: id,
      tableId: tableId,
      type: DiningServiceRequestType.values.firstWhere(
        (requestType) => requestType.wireName == type,
        orElse: () =>
            throw const FormatException('Unknown service request type'),
      ),
      status: status,
      note: json['note'] is String ? json['note'] as String : null,
    );
  }

  final String id;
  final String tableId;
  final DiningServiceRequestType type;
  final String status;
  final String? note;
}

final class DiningServiceRequestUpdate {
  const DiningServiceRequestUpdate({
    required this.eventType,
    required this.tableId,
    required this.requestId,
    required this.status,
  });

  factory DiningServiceRequestUpdate.fromEvent(ApiEvent event) {
    final tableId = event.data['tableId'];
    final requestId = event.data['requestId'] ?? event.resource.id;
    final status = event.data['status'];
    if (!event.eventType.startsWith('service_request.') ||
        tableId is! String ||
        requestId is! String ||
        status is! String) {
      throw const FormatException('Invalid dining service-request event');
    }
    return DiningServiceRequestUpdate(
      eventType: event.eventType,
      tableId: tableId,
      requestId: requestId,
      status: status,
    );
  }

  final String eventType;
  final String tableId;
  final String requestId;
  final String status;

  String get statusMessage => switch (status) {
    'open' => 'Your request is open and waiting for staff.',
    'claimed' => 'A staff member has claimed your request.',
    'handled' => 'Your request has been handled.',
    'cancelled' => 'Your request was cancelled.',
    _ => 'Your request status was updated.',
  };
}

final class DiningBillCheckout {
  const DiningBillCheckout({
    required this.tableId,
    required this.status,
    this.redirectUri,
  });

  factory DiningBillCheckout.fromJson(JsonObject json) {
    final tableId = json['tableId'];
    final status = json['status'];
    final paymentAction = json['paymentAction'];
    final redirectUrl = paymentAction is Map
        ? paymentAction['redirectUrl']
        : null;
    if (tableId is! String || tableId.isEmpty || status is! String) {
      throw const FormatException('Invalid table bill checkout response');
    }
    return DiningBillCheckout(
      tableId: tableId,
      status: status,
      redirectUri: redirectUrl is String ? Uri.tryParse(redirectUrl) : null,
    );
  }

  final String tableId;
  final String status;
  final Uri? redirectUri;
}
