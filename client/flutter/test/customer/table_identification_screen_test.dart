import 'package:digital_restaurant_system/customer/dining/dining.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('submits a trimmed table code', (tester) async {
    String? submitted;
    await tester.pumpWidget(
      MaterialApp(
        home: TableIdentificationScreen(
          onIdentifyTable: (code) => submitted = code,
        ),
      ),
    );

    await tester.enterText(find.byType(TextFormField), '  A12  ');
    await tester.tap(find.text('Continue'));
    await tester.pump();
    expect(submitted, 'A12');
  });

  testWidgets('explains inactive table service and how to contact staff', (
    tester,
  ) async {
    const session = DiningTableSession(
      tableId: 'table-1',
      tableLabel: 'Table 1',
      locationName: 'Main Restaurant',
      state: DiningTableState.inactive,
      contactInstructions: 'Use the call button beside the table.',
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TableIdentificationScreen(
          session: session,
          onIdentifyTable: (_) {},
        ),
      ),
    );

    expect(find.text('This table is not active'), findsOneWidget);
    expect(find.textContaining('Digital ordering'), findsOneWidget);
    expect(find.text('Use the call button beside the table.'), findsOneWidget);
  });

  testWidgets('explains when no server is assigned', (tester) async {
    const session = DiningTableSession(
      tableId: 'table-2',
      tableLabel: 'Table 2',
      locationName: 'Main Restaurant',
      state: DiningTableState.noServiceAssignment,
      contactInstructions: 'Ask the host stand to assign service.',
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TableIdentificationScreen(
          session: session,
          onIdentifyTable: (_) {},
        ),
      ),
    );

    expect(find.text('No server is assigned yet'), findsOneWidget);
    expect(
      find.textContaining('cannot start until service is assigned'),
      findsOneWidget,
    );
    expect(find.text('Ask the host stand to assign service.'), findsOneWidget);
  });
}
