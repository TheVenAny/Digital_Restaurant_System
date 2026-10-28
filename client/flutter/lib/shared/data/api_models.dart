typedef JsonObject = Map<String, Object?>;

enum ApiResourceKind {
  order('order'),
  staffQueue('staff_queue'),
  serviceRequests('service_requests'),
  locationOperations('location_operations');

  const ApiResourceKind(this.wireName);

  final String wireName;

  static ApiResourceKind fromWireName(String value) {
    return values.firstWhere(
      (kind) => kind.wireName == value,
      orElse: () => throw FormatException('Unknown resource kind: $value'),
    );
  }
}

final class ApiResource {
  const ApiResource({required this.kind, required this.id});

  factory ApiResource.fromJson(JsonObject json) {
    final kind = json['kind'];
    final id = json['id'];
    if (kind is! String || id is! String || id.isEmpty) {
      throw const FormatException('Invalid event resource');
    }
    return ApiResource(kind: ApiResourceKind.fromWireName(kind), id: id);
  }

  final ApiResourceKind kind;
  final String id;

  JsonObject toJson() => {'kind': kind.wireName, 'id': id};

  @override
  bool operator ==(Object other) {
    return other is ApiResource && other.kind == kind && other.id == id;
  }

  @override
  int get hashCode => Object.hash(kind, id);
}

final class ApiEvent {
  const ApiEvent({
    required this.eventId,
    required this.eventType,
    required this.occurredAt,
    required this.resource,
    required this.data,
  });

  factory ApiEvent.fromJson(JsonObject json) {
    final eventId = json['eventId'];
    final eventType = json['eventType'];
    final occurredAtValue = json['occurredAt'];
    final resourceValue = json['resource'];
    final dataValue = json['data'];

    if (eventId is! String || eventId.isEmpty || eventType is! String) {
      throw const FormatException('Invalid event identity');
    }
    if (occurredAtValue is! String) {
      throw const FormatException('Invalid event timestamp');
    }
    final occurredAt = DateTime.tryParse(occurredAtValue);
    if (occurredAt == null) {
      throw const FormatException('Invalid event timestamp');
    }
    if (resourceValue is! Map || dataValue is! Map) {
      throw const FormatException('Invalid event payload');
    }

    return ApiEvent(
      eventId: eventId,
      eventType: eventType,
      occurredAt: occurredAt.toUtc(),
      resource: ApiResource.fromJson(Map<String, Object?>.from(resourceValue)),
      data: Map<String, Object?>.from(dataValue),
    );
  }

  final String eventId;
  final String eventType;
  final DateTime occurredAt;
  final ApiResource resource;
  final JsonObject data;
}
