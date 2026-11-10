import 'package:flutter/material.dart';

import 'account_models.dart';

class RewardsScreen extends StatelessWidget {
  const RewardsScreen({
    required this.account,
    this.onApplyReward,
    this.isApplying = false,
    this.errorMessage,
    super.key,
  });

  final RewardAccountSnapshot account;
  final ValueChanged<RewardOffer>? onApplyReward;
  final bool isApplying;
  final String? errorMessage;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Rewards')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      account.enrolled
                          ? 'Points balance'
                          : 'Rewards not enrolled',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      account.enrolled
                          ? '${account.pointsBalance} points'
                          : 'Join rewards to earn points on eligible orders.',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                  ],
                ),
              ),
            ),
            if (errorMessage case final message?) ...[
              const SizedBox(height: 8),
              Text(
                message,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 16),
            Text(
              'Available rewards',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            if (account.offers.isEmpty)
              const Text('No rewards are available right now.')
            else
              for (final offer in account.offers)
                Card(
                  key: Key('reward-${offer.id}'),
                  child: ListTile(
                    title: Text(offer.name),
                    subtitle: Text(
                      '${offer.description}\n${offer.pointsCost} points${offer.eligible ? '' : ' · ${offer.ineligibilityReason ?? 'Not currently eligible'}'}',
                    ),
                    isThreeLine: true,
                    trailing: FilledButton(
                      onPressed:
                          !offer.eligible || isApplying || onApplyReward == null
                          ? null
                          : () => onApplyReward!(offer),
                      child: const Text('Apply'),
                    ),
                  ),
                ),
            const SizedBox(height: 12),
            const Text(
              'Eligibility and reward value are confirmed by the server before payment.',
            ),
          ],
        ),
      ),
    );
  }
}
