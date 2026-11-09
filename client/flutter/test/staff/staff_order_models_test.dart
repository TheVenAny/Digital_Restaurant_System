import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:digital_restaurant_system/staff/orders/orders.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('limits next kitchen status by fulfillment method', () {
    expect(
      StaffOrderStatus.preparing.nextStatusesFor(StaffFulfillmentMethod.pickup),
      [StaffOrderStatus.readyForPickup, StaffOrderStatus.cancelled],
    );
    expect(
      StaffOrderStatus.preparing.nextStatusesFor(
        StaffFulfillmentMethod.delivery,
      ),
      [StaffOrderStatus.outForDelivery, StaffOrderStatus.cancelled],
    );
    expect(
      StaffOrderStatus.fulfilled.nextStatusesFor(StaffFulfillmentMethod.pickup),
      isEmpty,
    );
  });

  test('builds the contract payload for a staff-entered order', () {
    final draft = StaffEnteredOrderDraft(
      locationId: 'restaurant-1',
      source: StaffOrderSource.phone,
      fulfillmentMethod: StaffFulfillmentMethod.pickup,
      lines: const [
        StaffOrderLine(
          menuItemId: 'item-1',
          name: 'Garden Pizza',
          quantity: 2,
          optionIds: ['extra-cheese'],
          notes: '  Cut into squares  ',
          lineTotal: MenuMoney(amountMinor: 2598, currency: 'USD'),
        ),
      ],
    );

    expect(draft.toJson(), {
      'locationId': 'restaurant-1',
      'source': 'phone',
      'fulfillmentMethod': 'pickup',
      'items': [
        {
          'menuItemId': 'item-1',
          'quantity': 2,
          'optionIds': ['extra-cheese'],
          'notes': 'Cut into squares',
        },
      ],
    });
  });
}
