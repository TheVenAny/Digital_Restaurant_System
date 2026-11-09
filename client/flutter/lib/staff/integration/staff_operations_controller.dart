import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';

import '../../shared/data/data.dart';
import '../orders/staff_order_models.dart';
import '../service/table_service_models.dart';

typedef IdempotencyKeyProvider = String Function();

final class StaffOperationsController extends ChangeNotifier {
  StaffOperationsController({
    required StaffOperationsGateway gateway,
    required LiveEventClient liveClient,
    required this.locationId,
    IdempotencyKeyProvider? idempotencyKeyProvider,
  }) : _gateway = gateway,
       _idempotencyKeyProvider =
           idempotencyKeyProvider ?? _defaultIdempotencyKey {
    _live = OperationalLiveSession(
      client: liveClient,
      onRefresh: _refreshFromLiveEvent,
      onAccessRevoked: _handleAccessRevoked,
      onError: _handleError,
    );
  }

  final StaffOperationsGateway _gateway;
  final IdempotencyKeyProvider _idempotencyKeyProvider;
  final String locationId;
  late final OperationalLiveSession _live;

  List<StaffQueueOrder> _orders = const [];
  List<StaffServiceRequest> _serviceRequests = const [];
  bool _isLoading = false;
  bool _accessDenied = false;
  String? _errorMessage;

  List<StaffQueueOrder> get orders => _orders;
  List<StaffServiceRequest> get serviceRequests => _serviceRequests;
  bool get isLoading => _isLoading;
  bool get accessDenied => _accessDenied;
  String? get errorMessage => _errorMessage;

  Future<void> initialize() async {
    await refreshAll();
    if (!_accessDenied) await _live.start(locationId);
  }

  Future<void> refreshAll() async {
    await _run(() async {
      final results = await Future.wait<Object>([
        _gateway.getStaffQueue(locationId),
        _gateway.getServiceRequests(locationId),
      ]);
      _orders = results[0] as List<StaffQueueOrder>;
      _serviceRequests = results[1] as List<StaffServiceRequest>;
    });
  }

  Future<void> refreshQueue() async {
    await _run(() async {
      _orders = await _gateway.getStaffQueue(locationId);
    });
  }

  Future<void> refreshServiceRequests() async {
    await _run(() async {
      _serviceRequests = await _gateway.getServiceRequests(locationId);
    });
  }

  Future<void> updateOrderStatus(
    String orderId,
    StaffStatusUpdateDraft draft,
  ) async {
    await _run(() async {
      final updated = await _gateway.updateOrderStatus(orderId, draft);
      final index = _orders.indexWhere((order) => order.id == updated.id);
      if (index < 0) {
        _orders = [..._orders, updated];
      } else {
        final next = [..._orders];
        next[index] = updated;
        _orders = next;
      }
    });
  }

  Future<void> recordOrder(StaffEnteredOrderDraft draft) async {
    await _run(() async {
      await _gateway.createStaffOrder(
        draft,
        idempotencyKey: _idempotencyKeyProvider(),
      );
      _orders = await _gateway.getStaffQueue(locationId);
    });
  }

  Future<void> updateServiceRequest(StaffServiceRequestUpdate update) async {
    await _run(() async {
      await _gateway.updateServiceRequest(update);
      _serviceRequests = await _gateway.getServiceRequests(locationId);
    });
  }

  Future<void> _refreshFromLiveEvent(OperationalRefreshTarget target) async {
    switch (target) {
      case OperationalRefreshTarget.staffQueue:
        await refreshQueue();
      case OperationalRefreshTarget.serviceRequests:
        await refreshServiceRequests();
      case OperationalRefreshTarget.locationOperations:
        break;
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await action();
      _accessDenied = false;
    } on OperationalAccessDeniedException catch (error) {
      _denyAccess(error.message);
    } on Object catch (error) {
      _errorMessage = error.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  void _handleAccessRevoked(ApiResource? _) {
    _denyAccess('Your access to this location was revoked.');
    notifyListeners();
  }

  void _denyAccess(String message) {
    _accessDenied = true;
    _errorMessage = message;
    _orders = const [];
    _serviceRequests = const [];
  }

  void _handleError(Object error) {
    _errorMessage = error.toString();
    notifyListeners();
  }

  @override
  void dispose() {
    unawaited(_live.dispose());
    super.dispose();
  }

  static String _defaultIdempotencyKey() {
    final random = Random.secure();
    final bytes = List<int>.generate(18, (_) => random.nextInt(256));
    return base64UrlEncode(bytes).replaceAll('=', '');
  }
}
