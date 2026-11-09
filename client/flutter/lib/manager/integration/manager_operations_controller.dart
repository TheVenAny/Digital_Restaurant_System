import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../shared/data/data.dart';
import '../operations/location_operations_models.dart';

final class ManagerOperationsController extends ChangeNotifier {
  ManagerOperationsController({
    required ManagerOperationsGateway gateway,
    required LiveEventClient liveClient,
    required LocationOperationsSnapshot initialOperations,
    TruckPositionSnapshot? initialTruckPosition,
    DateTime Function()? now,
  }) : _gateway = gateway,
       _operations = initialOperations,
       _truckPosition = initialTruckPosition,
       _now = now ?? DateTime.now {
    _live = OperationalLiveSession(
      client: liveClient,
      onRefresh: _refreshFromLiveEvent,
      onAccessRevoked: _handleAccessRevoked,
      onError: _handleError,
    );
  }

  final ManagerOperationsGateway _gateway;
  final DateTime Function() _now;
  late final OperationalLiveSession _live;
  LocationOperationsSnapshot? _operations;
  TruckPositionSnapshot? _truckPosition;
  bool _isSaving = false;
  bool _accessDenied = false;
  String? _errorMessage;

  LocationOperationsSnapshot? get operations => _operations;
  TruckPositionSnapshot? get truckPosition => _truckPosition;
  bool get isSaving => _isSaving;
  bool get accessDenied => _accessDenied;
  String? get errorMessage => _errorMessage;

  String get locationId {
    final operations = _operations;
    if (operations == null) throw StateError('Location access is unavailable');
    return operations.locationId;
  }

  Future<void> initialize() async {
    final id = locationId;
    await refreshLiveLocation();
    if (!_accessDenied) await _live.start(id);
  }

  Future<void> saveOperations(LocationOperationsDraft draft) async {
    final current = _operations;
    if (current == null) return;
    await _run(() async {
      await _gateway.updateLocationOperations(current.locationId, draft);
      _operations = LocationOperationsSnapshot(
        locationId: current.locationId,
        locationName: current.locationName,
        locationType: current.locationType,
        availability: draft.availability,
        serviceModes: draft.serviceModes,
        hours: draft.hours,
        maxConcurrentOrders: draft.maxConcurrentOrders,
      );
    });
  }

  Future<void> saveTruckPosition(TruckPositionDraft draft) async {
    final current = _operations;
    if (current == null) return;
    await _run(() async {
      await _gateway.updateTruckPosition(current.locationId, draft);
      _truckPosition = TruckPositionSnapshot(
        locationId: current.locationId,
        locationName: current.locationName,
        coordinates: draft.coordinates,
        availability: draft.availability,
        lastUpdatedAt: _now().toUtc(),
      );
    });
  }

  Future<void> refreshLiveLocation() async {
    final current = _operations;
    if (current == null) return;
    await _run(() async {
      final live = await _gateway.getManagedLocation(current.locationId);
      _operations = LocationOperationsSnapshot(
        locationId: current.locationId,
        locationName: live.locationName,
        locationType: live.locationType,
        availability: live.availability,
        serviceModes: current.serviceModes,
        hours: current.hours,
        maxConcurrentOrders: current.maxConcurrentOrders,
      );
      if (live.coordinates case final coordinates?) {
        _truckPosition = TruckPositionSnapshot(
          locationId: current.locationId,
          locationName: live.locationName,
          coordinates: coordinates,
          availability: live.availability,
          lastUpdatedAt: live.locationUpdatedAt ?? _now().toUtc(),
        );
      }
    });
  }

  Future<void> _refreshFromLiveEvent(OperationalRefreshTarget target) async {
    if (target == OperationalRefreshTarget.locationOperations) {
      await refreshLiveLocation();
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    _isSaving = true;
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
      _isSaving = false;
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
    _operations = null;
    _truckPosition = null;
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
}
