import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../shared/data/rest_client.dart';
import '../menu/meal_customization_dialog.dart';
import '../menu/menu_models.dart';
import 'dine_in_menu_screen.dart';
import 'dining_api.dart';
import 'dining_models.dart';
import 'service_request_screen.dart';
import 'table_bill_screen.dart';
import 'table_identification_screen.dart';
import 'table_order_review_screen.dart';

enum _DineInStage { identify, menu, review, assistance, bill }

/// Orchestrates the complete guest dine-in journey for a selected restaurant.
class DineInCustomerFlow extends StatefulWidget {
  const DineInCustomerFlow({
    required this.locationId,
    required this.locationName,
    required this.menu,
    required this.apiClient,
    super.key,
  });

  final String locationId;
  final String locationName;
  final List<CustomerMenuItem> menu;
  final DiningApiClient apiClient;

  @override
  State<DineInCustomerFlow> createState() => _DineInCustomerFlowState();
}

class _DineInCustomerFlowState extends State<DineInCustomerFlow> {
  _DineInStage _stage = _DineInStage.identify;
  DiningTableSession? _session;
  DiningBill? _bill;
  final List<DiningCartLine> _cart = [];
  bool _isLoading = false;
  String? _submissionError;
  String? _requestSuccess;
  String? _requestError;

  Future<void> _identifyTable(String tableCode) async {
    setState(() {
      _isLoading = true;
      _session = null;
    });
    try {
      final bill = await widget.apiClient.loadTableBill(tableCode);
      if (!mounted) return;
      setState(() {
        _bill = bill;
        _session = DiningTableSession(
          tableId: tableCode,
          tableLabel: 'Table $tableCode',
          locationName: widget.locationName,
          state: DiningTableState.active,
        );
        _isLoading = false;
        _stage = _DineInStage.menu;
      });
    } on ApiHttpException catch (error) {
      if (!mounted) return;
      setState(() {
        _session = DiningTableSession(
          tableId: tableCode,
          tableLabel: 'Table $tableCode',
          locationName: widget.locationName,
          state: DiningTableState.inactive,
          contactInstructions: error.message,
        );
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _session = DiningTableSession(
          tableId: tableCode,
          tableLabel: 'Table $tableCode',
          locationName: widget.locationName,
          state: DiningTableState.inactive,
          contactInstructions: 'The table could not be checked: $error',
        );
        _isLoading = false;
      });
    }
  }

  Future<void> _addItem(CustomerMenuItem item) async {
    final choices = item.options.isEmpty
        ? const <MenuOptionChoice>[]
        : await showDialog<List<MenuOptionChoice>>(
            context: context,
            builder: (_) => MealCustomizationDialog(item: item),
          );
    if (!mounted || choices == null) return;
    setState(() {
      _cart.add(
        DiningCartLine(
          menuItemId: item.id,
          name: item.name,
          quantity: 1,
          lineTotal: item.priceWithChoices(choices),
          selectedOptionIds: [for (final choice in choices) choice.id],
          selectedOptionLabels: [for (final choice in choices) choice.name],
        ),
      );
    });
  }

  MenuMoney get _cartTotal {
    final currency = _cart.isEmpty ? 'USD' : _cart.first.lineTotal.currency;
    return MenuMoney(
      amountMinor: _cart.fold(
        0,
        (total, line) => total + line.lineTotal.amountMinor,
      ),
      currency: currency,
    );
  }

  Future<void> _submitOrder() async {
    final session = _session;
    if (session == null || _cart.isEmpty) return;
    setState(() {
      _isLoading = true;
      _submissionError = null;
    });
    try {
      final receipt = await widget.apiClient.submitTableOrder(
        tableId: session.tableId,
        lines: List.unmodifiable(_cart),
      );
      if (!mounted) return;
      setState(() {
        _cart.clear();
        _isLoading = false;
        _stage = _DineInStage.menu;
      });
      _showMessage('Order ${receipt.orderId} was sent to the kitchen.');
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _submissionError = error.toString();
      });
    }
  }

  Future<void> _submitServiceRequest(DiningServiceRequestDraft draft) async {
    final session = _session;
    if (session == null) return;
    setState(() {
      _isLoading = true;
      _requestSuccess = null;
      _requestError = null;
    });
    try {
      final request = await widget.apiClient.requestService(
        tableId: session.tableId,
        draft: draft,
      );
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _requestSuccess =
            'Request ${request.id} is open and waiting for staff.';
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _requestError = error.toString();
      });
    }
  }

  Future<void> _openBill() async {
    final session = _session;
    if (session == null) return;
    setState(() => _isLoading = true);
    try {
      final bill = await widget.apiClient.loadTableBill(session.tableId);
      if (!mounted) return;
      setState(() {
        _bill = bill;
        _isLoading = false;
        _submissionError = null;
        _stage = _DineInStage.bill;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage('The table bill could not be loaded: $error');
    }
  }

  Future<void> _startBillCheckout(MenuMoney tip) async {
    final session = _session;
    if (session == null) return;
    setState(() {
      _isLoading = true;
      _submissionError = null;
    });
    try {
      final checkout = await widget.apiClient.checkoutTableBill(
        tableId: session.tableId,
        tip: tip,
        idempotencyKey:
            'table-checkout-${DateTime.now().microsecondsSinceEpoch}',
      );
      final redirect = checkout.redirectUri;
      if (redirect == null ||
          !redirect.hasAuthority ||
          (redirect.scheme != 'https' && redirect.scheme != 'http')) {
        throw StateError('The payment provider returned an invalid link.');
      }
      final opened = await launchUrl(
        redirect,
        mode: LaunchMode.externalApplication,
      );
      if (!opened) throw StateError('Secure payment could not be opened.');
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage(
        'Complete payment with the provider, then return and refresh the bill.',
      );
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _submissionError = error.toString();
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final session = _session;
    return switch (_stage) {
      _DineInStage.identify => TableIdentificationScreen(
        onIdentifyTable: _identifyTable,
        session: session,
        isLoading: _isLoading,
      ),
      _DineInStage.menu => DineInMenuScreen(
        session: session!,
        items: widget.menu,
        cartItemCount: _cart.length,
        onAddItem: _addItem,
        onViewOrder: () => setState(() => _stage = _DineInStage.review),
        onRequestAssistance: () =>
            setState(() => _stage = _DineInStage.assistance),
        onViewBill: _openBill,
      ),
      _DineInStage.review => TableOrderReviewScreen(
        session: session!,
        lines: _cart,
        total: _cartTotal,
        onSubmitOrder: _submitOrder,
        onBack: () => setState(() => _stage = _DineInStage.menu),
        isSubmitting: _isLoading,
        submissionError: _submissionError,
      ),
      _DineInStage.assistance => DiningServiceRequestScreen(
        session: session!,
        onSubmit: _submitServiceRequest,
        onBack: () => setState(() => _stage = _DineInStage.menu),
        isSubmitting: _isLoading,
        successMessage: _requestSuccess,
        errorMessage: _requestError,
      ),
      _DineInStage.bill => TableBillScreen(
        session: session!,
        bill: _bill!,
        onStartCheckout: _startBillCheckout,
        onBack: () => setState(() => _stage = _DineInStage.menu),
        isSubmitting: _isLoading,
        checkoutError: _submissionError,
      ),
    };
  }
}
