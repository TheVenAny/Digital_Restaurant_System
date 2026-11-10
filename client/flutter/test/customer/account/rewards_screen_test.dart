import 'package:digital_restaurant_system/customer/account/account.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('shows reward eligibility and only applies eligible rewards', (
    tester,
  ) async {
    RewardOffer? applied;
    const eligible = RewardOffer(
      id: 'reward-5',
      name: r'$5 off',
      description: 'Save on an eligible order.',
      pointsCost: 500,
      eligible: true,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: RewardsScreen(
          account: RewardAccountSnapshot(
            pointsBalance: 720,
            enrolled: true,
            offers: const [
              eligible,
              RewardOffer(
                id: 'reward-free-item',
                name: 'Free entrée',
                description: 'Redeem on a qualifying order.',
                pointsCost: 1000,
                eligible: false,
                ineligibilityReason: '280 more points needed',
              ),
            ],
          ),
          onApplyReward: (reward) => applied = reward,
        ),
      ),
    );

    expect(find.text('720 points'), findsOneWidget);
    expect(find.textContaining('280 more points needed'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Apply'), findsNWidgets(2));

    await tester.tap(find.widgetWithText(FilledButton, 'Apply').first);
    expect(applied?.id, 'reward-5');
  });
}
