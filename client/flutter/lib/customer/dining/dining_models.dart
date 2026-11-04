import '../menu/menu_models.dart';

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
