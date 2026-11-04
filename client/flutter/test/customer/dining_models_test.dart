import 'package:digital_restaurant_system/customer/dining/dining.dart';
import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('calculates optional tip from the bill subtotal', () {
    const bill = DiningBill(
      tableId: 'table-1',
      lines: [],
      subtotal: MenuMoney(amountMinor: 1000, currency: 'USD'),
      tax: MenuMoney(amountMinor: 80, currency: 'USD'),
      amountDueBeforeTip: MenuMoney(amountMinor: 1080, currency: 'USD'),
    );

    final tip = bill.tipForPercent(20);
    expect(tip.formatted, r'$2.00');
    expect(bill.totalWithTip(tip).formatted, r'$12.80');
  });

  test('rejects service-request notes longer than the contract limit', () {
    expect(
      () => DiningServiceRequestDraft(
        type: DiningServiceRequestType.other,
        note: 'x' * 501,
      ),
      throwsArgumentError,
    );
  });
}
