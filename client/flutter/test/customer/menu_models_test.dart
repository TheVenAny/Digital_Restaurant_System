import 'package:digital_restaurant_system/customer/menu/menu.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses menu price, options, nutrition, and disclosures', () {
    final item = CustomerMenuItem.fromJson({
      'id': 'pizza-1',
      'name': 'Garden Pizza',
      'description': 'Roasted vegetables and mozzarella',
      'price': {'amountMinor': 1299, 'currency': 'USD'},
      'available': true,
      'dietaryAttributes': ['Vegetarian'],
      'nutrition': {'calories': 720, 'proteinGrams': 28},
      'allergenInformation': 'Contains milk and wheat',
      'options': [
        {
          'id': 'size',
          'name': 'Size',
          'required': true,
          'minSelections': 1,
          'maxSelections': 1,
          'choices': [
            {'id': 'small', 'name': 'Small'},
            {
              'id': 'large',
              'name': 'Large',
              'priceAdjustment': {'amountMinor': 200, 'currency': 'USD'},
            },
          ],
        },
      ],
    });

    expect(item.price.formatted, r'$12.99');
    expect(item.options.single.required, isTrue);
    expect(
      item.options.single.choices.last.priceAdjustment?.formatted,
      r'$2.00',
    );
    expect(item.nutrition?.values['calories'], '720');
    expect(item.allergenInformation, 'Contains milk and wheat');
  });
}
