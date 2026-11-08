import 'dart:async';

import '../../shared/data/api_models.dart';
import '../../shared/data/rest_client.dart';
import '../../shared/data/websocket_client.dart';
import '../menu/menu_models.dart';
import 'dining_models.dart';

final class DiningOrderReceipt {
  const DiningOrderReceipt({required this.orderId, required this.status});

  factory DiningOrderReceipt.fromJson(JsonObject json) {
    final orderId = json['id'];
    final status = json['status'];
    if (orderId is! String || orderId.isEmpty || status is! String) {
      throw const FormatException('Invalid table order response');
    }
    return DiningOrderReceipt(orderId: orderId, status: status);
  }

  final String orderId;
  final String status;
}

/// REST and live-event access for the customer-facing dine-in workflow.
final class DiningApiClient {
  DiningApiClient({
    required RestClient restClient,
    RecoveringWebSocketClient? websocketClient,
  }) : _restClient = restClient,
       _websocketClient = websocketClient;

  final RestClient _restClient;
  final RecoveringWebSocketClient? _websocketClient;

  Future<DiningOrderReceipt> submitTableOrder({
    required String tableId,
    required List<DiningCartLine> lines,
  }) async {
    final response = await _restClient.post(
      '${_tablePath(tableId)}/orders',
      body: {
        'items': [
          for (final line in lines)
            {
              'menuItemId': line.menuItemId,
              'quantity': line.quantity,
              'optionIds': line.selectedOptionIds,
              if (line.notes != null) 'notes': line.notes,
            },
        ],
      },
      decode: (payload) => Map<String, Object?>.from(payload as Map),
    );
    return DiningOrderReceipt.fromJson(response.data);
  }

  Future<DiningServiceRequest> requestService({
    required String tableId,
    required DiningServiceRequestDraft draft,
  }) async {
    final note = draft.note;
    final response = await _restClient.post(
      '${_tablePath(tableId)}/service-requests',
      body: {
        'requestType': draft.type.wireName,
        if (note != null && note.isNotEmpty) 'note': note,
      },
      decode: (payload) => Map<String, Object?>.from(payload as Map),
    );
    return DiningServiceRequest.fromJson(response.data);
  }

  Future<DiningBill> loadTableBill(String tableId) async {
    final response = await _restClient.get(
      '${_tablePath(tableId)}/bill',
      decode: (payload) => Map<String, Object?>.from(payload as Map),
    );
    return DiningBill.fromJson(response.data);
  }

  Future<DiningBillCheckout> checkoutTableBill({
    required String tableId,
    required MenuMoney tip,
    required String idempotencyKey,
  }) async {
    final response = await _restClient.post(
      '${_tablePath(tableId)}/bill/checkout',
      body: {
        'tip': {'amountMinor': tip.amountMinor, 'currency': tip.currency},
      },
      headers: {'Idempotency-Key': idempotencyKey},
      decode: (payload) => Map<String, Object?>.from(payload as Map),
    );
    return DiningBillCheckout.fromJson(response.data);
  }

  Stream<DiningServiceRequestUpdate> watchTableServiceRequests({
    required String tableId,
    required String locationId,
  }) {
    final websocket = _websocketClient;
    if (websocket == null) {
      return const Stream.empty();
    }
    final resource = ApiResource(
      kind: ApiResourceKind.serviceRequests,
      id: locationId,
      locationId: locationId,
    );
    websocket.subscribe(resource);
    return websocket.events
        .where(
          (event) =>
              event.resource.locationId == locationId &&
              event.eventType.startsWith('service_request.') &&
              event.data['tableId'] == tableId,
        )
        .map(DiningServiceRequestUpdate.fromEvent);
  }

  void stopWatchingTableServiceRequests(String locationId) {
    _websocketClient?.unsubscribe(
      ApiResource(
        kind: ApiResourceKind.serviceRequests,
        id: locationId,
        locationId: locationId,
      ),
    );
  }

  String _tablePath(String tableId) {
    if (tableId.trim().isEmpty) {
      throw ArgumentError.value(tableId, 'tableId', 'must not be empty');
    }
    return '/tables/${Uri.encodeComponent(tableId)}';
  }
}
