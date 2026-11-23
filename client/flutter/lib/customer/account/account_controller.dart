import 'package:flutter/foundation.dart';

import 'account_api.dart';
import 'account_models.dart';

/// State used to bind the account and reward screens to their REST gateway.
final class CustomerAccountController extends ChangeNotifier {
  CustomerAccountController({
    required CustomerAccountGateway gateway,
    CustomerPreferenceSnapshot? initialPreferences,
  }) : _gateway = gateway,
       _preferences = initialPreferences ?? CustomerPreferenceSnapshot();

  final CustomerAccountGateway _gateway;
  CustomerPreferenceSnapshot _preferences;
  List<AccountOrderSummary> _orders = const [];
  RewardAdjustedOrderSummary? _rewardAdjustedOrder;
  RewardAccountSnapshot? _rewards;
  bool _isBusy = false;
  String? _errorMessage;

  CustomerPreferenceSnapshot get preferences => _preferences;
  List<AccountOrderSummary> get orders => _orders;
  RewardAdjustedOrderSummary? get rewardAdjustedOrder => _rewardAdjustedOrder;
  RewardAccountSnapshot? get rewards => _rewards;
  bool get isBusy => _isBusy;
  String? get errorMessage => _errorMessage;

  Future<void> loadPreferences() =>
      _run(() async => _preferences = await _gateway.loadPreferences());

  Future<void> savePreferences(CustomerPreferenceDraft draft) =>
      _run(() async => _preferences = await _gateway.savePreferences(draft));

  Future<void> loadOrderHistory() => _run(() async {
    _orders = List.unmodifiable(await _gateway.loadOrderHistory());
  });

  Future<void> loadRewards() =>
      _run(() async => _rewards = await _gateway.loadRewards());

  Future<void> applyReward({
    required String orderId,
    required String rewardId,
  }) => _run(() async {
    // This value is returned by the server and is the checkout source of truth.
    _rewardAdjustedOrder = await _gateway.applyReward(
      orderId: orderId,
      rewardId: rewardId,
    );
  });

  Future<void> _run(Future<void> Function() action) async {
    _isBusy = true;
    _errorMessage = null;
    notifyListeners();
    try {
      await action();
    } on Object catch (error) {
      _errorMessage = error.toString();
    } finally {
      _isBusy = false;
      notifyListeners();
    }
  }
}
