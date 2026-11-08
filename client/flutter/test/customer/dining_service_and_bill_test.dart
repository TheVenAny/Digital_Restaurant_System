import 'package:digital_restaurant_system/customer/dining/dining.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const session = DiningTableSession(
    tableId: 'table-1',
    tableLabel: 'Table 1',
    locationName: 'Main Restaurant',
    state: DiningTableState.active,
  );

  testWidgets('submits a server assistance request with a note', (
    tester,
  ) async {
    DiningServiceRequestDraft? submitted;
    await tester.pumpWidget(
      MaterialApp(
        home: DiningServiceRequestScreen(
          session: session,
          onSubmit: (draft) => submitted = draft,
        ),
      ),
    );

    await tester.enterText(
      find.byType(TextFormField),
      'Please bring an extra napkin.',
    );
    await tester.tap(find.text('Notify staff'));
    await tester.pump();
    expect(submitted?.type, DiningServiceRequestType.server);
    expect(submitted?.note, 'Please bring an extra napkin.');
  });

  testWidgets('adds an optional tip before hosted bill checkout', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(900, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    const bill = DiningBill(
      tableId: 'table-1',
      lines: [
        DiningBillLine(
          name: 'Garden Pizza',
          quantity: 1,
          lineTotal: MenuMoney(amountMinor: 1000, currency: 'USD'),
        ),
      ],
      subtotal: MenuMoney(amountMinor: 1000, currency: 'USD'),
      tax: MenuMoney(amountMinor: 80, currency: 'USD'),
      amountDueBeforeTip: MenuMoney(amountMinor: 1080, currency: 'USD'),
    );
    MenuMoney? selectedTip;

    await tester.pumpWidget(
      MaterialApp(
        home: TableBillScreen(
          session: session,
          bill: bill,
          onStartCheckout: (tip) => selectedTip = tip,
        ),
      ),
    );

    await tester.tap(find.text('20%'));
    await tester.pump();
    expect(find.text(r'$2.00'), findsOneWidget);
    expect(find.text(r'$12.80'), findsOneWidget);
    await tester.tap(find.text('Continue to secure payment'));
    expect(selectedTip?.formatted, r'$2.00');
  });

  testWidgets('shows service-request status updates for the active table', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: DiningServiceRequestScreen(
          session: session,
          onSubmit: (_) {},
          updates: Stream.value(
            const DiningServiceRequestUpdate(
              eventType: 'service_request.updated',
              tableId: 'table-1',
              requestId: 'request-1',
              status: 'claimed',
            ),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(
      find.text('A staff member has claimed your request.'),
      findsOneWidget,
    );
  });
}
