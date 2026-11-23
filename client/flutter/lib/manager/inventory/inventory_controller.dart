import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../shared/data/operational_live_updates.dart';
import '../../shared/data/websocket_client.dart';
import 'inventory_api.dart';
import 'inventory_models.dart';

typedef InventoryReload =
    Future<List<InventoryBalanceSnapshot>> Function(String locationId);

/// Connects the inventory dashboard to REST and location-scoped live refreshes.
final class InventoryController extends ChangeNotifier {
  InventoryController({
    required String locationId,
    required InventoryGateway gateway,
    required InventoryReload reload,
    required LiveEventClient liveClient,
    List<InventoryBalanceSnapshot> initialBalances = const [],
  }) : _locationId = locationId,
       _gateway = gateway,
       _reload = reload,
       _balances = List.unmodifiable(
         initialBalances.where((balance) => balance.locationId == locationId),
       ) {
    _live = LocationDataLiveSession(
      client: liveClient,
      onRefresh: _handleLiveRefresh,
      onAccessRevoked: (_) => _denyAccess(),
      onError: _setError,
    );
  }

  final String _locationId;
  final InventoryGateway _gateway;
  final InventoryReload _reload;
  late final LocationDataLiveSession _live;
  List<InventoryBalanceSnapshot> _balances;
  bool _isBusy = false;
  bool _accessDenied = false;
  String? _errorMessage;

  String get locationId => _locationId;
  List<InventoryBalanceSnapshot> get balances => _balances;
  bool get isBusy => _isBusy;
  bool get accessDenied => _accessDenied;
  String? get errorMessage => _errorMessage;

  Future<void> initialize() async {
    await refresh();
    if (!_accessDenied) await _live.start(_locationId);
  }

  Future<void> refresh() => _run(() async {
    final loaded = await _reload(_locationId);
    _balances = List.unmodifiable(
      loaded.where((balance) => balance.locationId == _locationId),
    );
  });

  Future<void> adjust(
    String ingredientId,
    InventoryAdjustmentDraft adjustment,
  ) => _run(() async {
    final updated = await _gateway.adjustInventory(
      locationId: _locationId,
      ingredientId: ingredientId,
      adjustment: adjustment,
    );
    final next = [..._balances];
    final index = next.indexWhere(
      (balance) => balance.ingredientId == updated.ingredientId,
    );
    if (index < 0) {
      next.add(updated);
    } else {
      next[index] = updated;
    }
    _balances = List.unmodifiable(next);
  });

  Future<void> _handleLiveRefresh(LocationDataRefreshTarget target) async {
    if (target == LocationDataRefreshTarget.inventory ||
        target == LocationDataRefreshTarget.menu) {
      await refresh();
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await action();
      _accessDenied = false;
    } on InventoryAccessDeniedException catch (error) {
      _accessDenied = true;
      _balances = const [];
      _errorMessage = error.message;
    } on Object catch (error) {
      _errorMessage = error.toString();
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }

  void _denyAccess() {
    _accessDenied = true;
    _balances = const [];
    _errorMessage = 'Your access to this location was revoked.';
    notifyListeners();
  }

  void _setError(Object error) {
    _errorMessage = error.toString();
    notifyListeners();
  }

  @override
  void dispose() {
    unawaited(_live.dispose());
    super.dispose();
  }
}
