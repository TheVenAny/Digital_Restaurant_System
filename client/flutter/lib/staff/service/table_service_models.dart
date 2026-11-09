enum StaffServiceRequestType {
  server('server', 'Server assistance'),
  bill('bill', 'Bill request'),
  other('other', 'Other request');

  const StaffServiceRequestType(this.wireName, this.label);

  final String wireName;
  final String label;
}

enum StaffServiceRequestStatus {
  open('open', 'Open'),
  claimed('claimed', 'Claimed'),
  handled('handled', 'Handled'),
  cancelled('cancelled', 'Cancelled');

  const StaffServiceRequestStatus(this.wireName, this.label);

  final String wireName;
  final String label;
}

final class StaffTableAssignment {
  const StaffTableAssignment({
    required this.tableId,
    required this.tableLabel,
    required this.locationId,
    required this.assignedStaffNames,
    required this.activeSince,
    this.active = true,
  });

  final String tableId;
  final String tableLabel;
  final String locationId;
  final List<String> assignedStaffNames;
  final DateTime activeSince;
  final bool active;
}

final class StaffServiceRequest {
  const StaffServiceRequest({
    required this.id,
    required this.tableId,
    required this.tableLabel,
    required this.type,
    required this.status,
    required this.createdAt,
    this.note,
    this.claimedByName,
  });

  final String id;
  final String tableId;
  final String tableLabel;
  final StaffServiceRequestType type;
  final StaffServiceRequestStatus status;
  final DateTime createdAt;
  final String? note;
  final String? claimedByName;

  bool get canClaim => status == StaffServiceRequestStatus.open;
  bool get canHandle => status == StaffServiceRequestStatus.claimed;
}

enum StaffServiceRequestAction {
  claim('claimed'),
  handle('handled');

  const StaffServiceRequestAction(this.wireStatus);

  final String wireStatus;
}

final class StaffServiceRequestUpdate {
  const StaffServiceRequestUpdate({
    required this.requestId,
    required this.action,
  });

  final String requestId;
  final StaffServiceRequestAction action;

  Map<String, Object?> toJson() => {'status': action.wireStatus};
}
