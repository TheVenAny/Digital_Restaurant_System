import 'package:digital_restaurant_system/app.dart';
import 'package:digital_restaurant_system/shared/data/api_config.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('root app exposes customer, staff, and manager portals', (
    tester,
  ) async {
    await tester.pumpWidget(
      RestaurantApp(
        config: ApiConfig(baseUri: Uri.parse('http://localhost:8000/api/v1')),
      ),
    );

    expect(find.text('Digital Restaurant System'), findsOneWidget);
    expect(find.text('Customer'), findsOneWidget);
    expect(find.text('Staff'), findsOneWidget);
    expect(find.text('Manager'), findsOneWidget);
  });
}
