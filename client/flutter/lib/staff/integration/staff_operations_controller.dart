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
    OperationalRefreshTarget? refreshTarget,
    IdempotencyKeyProvider? idempotencyKeyProvider,
  }) : _gateway = gateway,
       _refreshTarget = refreshTarget,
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
  final OperationalRefreshTarget? _refreshTarget;
  final IdempotencyKeyProvider _idempotencyKeyProvider;
  final String locationId;
  late final OperationalLiveSession _live;

  List<StaffQueueOrder> _orders = const [];
  List<StaffServiceRequest> _serviceRequests = const [];
  bool _isLoading = false;
  bool _accessDenied = false;
  bool _disposed = false;
  String? _errorMessage;
  String? _serviceRequestsErrorMessage;

  List<StaffQueueOrder> get orders => _orders;
  List<StaffServiceRequest> get serviceRequests => _serviceRequests;
  bool get isLoading => _isLoading;
  bool get accessDenied => _accessDenied;
  String? get errorMessage => _errorMessage;
  String? get serviceRequestsErrorMessage =>
      _accessDenied ? _errorMessage : _serviceRequestsErrorMessage;

  Future<void> initialize() async {
    final target = _refreshTarget;
    if (target == null) {
      await refreshAll();
    } else {
      await _refreshFromLiveEvent(target);
    }
    if (!_accessDenied && !_disposed) await _live.start(locationId);
  }

  Future<void> refreshAll() async {
    await _run(() async {
      await Future.wait<void>([_loadQueue(), _loadServiceRequests()]);
    });
  }

  Future<void> refreshQueue() => _run(_loadQueue);

  Future<void> _loadQueue() async {
    _orders = await _gateway.getStaffQueue(locationId);
  }

  Future<void> refreshServiceRequests() async {
    await _run(_loadServiceRequests, serviceRequests: true);
  }

  Future<void> _loadServiceRequests() async {
    _serviceRequestsErrorMessage = null;
    try {
      _serviceRequests = await _gateway.getServiceRequests(locationId);
    } on OperationalAccessDeniedException {
      rethrow;
    } on Object catch (error) {
      _serviceRequestsErrorMessage = error.toString();
    }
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
      await _loadServiceRequests();
    }, serviceRequests: true);
  }

  Future<void> _refreshFromLiveEvent(OperationalRefreshTarget target) async {
    if (_refreshTarget != null && _refreshTarget != target) return;
    switch (target) {
      case OperationalRefreshTarget.staffQueue:
        await refreshQueue();
      case OperationalRefreshTarget.serviceRequests:
        await refreshServiceRequests();
      case OperationalRefreshTarget.locationOperations:
        break;
    }
  }

  Future<void> _run(
    Future<void> Function() action, {
    bool serviceRequests = false,
  }) async {
    if (_disposed) return;
    _isLoading = true;
    if (serviceRequests) {
      _serviceRequestsErrorMessage = null;
    } else {
      _errorMessage = null;
    }
    notifyListeners();
    try {
      await action();
      _accessDenied = false;
    } on OperationalAccessDeniedException catch (error) {
      _denyAccess(error.message);
    } on Object catch (error) {
      if (serviceRequests) {
        _serviceRequestsErrorMessage = error.toString();
      } else {
        _errorMessage = error.toString();
      }
    } finally {
      _isLoading = false;
      if (!_disposed) notifyListeners();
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
    _disposed = true;
    unawaited(_live.dispose());
    super.dispose();
  }

  static String _defaultIdempotencyKey() {
    final random = Random.secure();
    final bytes = List<int>.generate(18, (_) => random.nextInt(256));
    return base64UrlEncode(bytes).replaceAll('=', '');
  }
}
