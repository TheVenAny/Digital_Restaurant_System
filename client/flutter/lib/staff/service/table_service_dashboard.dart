import 'package:flutter/material.dart';

import 'table_service_models.dart';

class TableServiceDashboard extends StatelessWidget {
  const TableServiceDashboard({
    required this.locationName,
    required this.assignments,
    required this.requests,
    required this.onUpdateRequest,
    required this.onRefresh,
    this.isLoading = false,
    this.errorMessage,
    super.key,
  });

  final String locationName;
  final List<StaffTableAssignment> assignments;
  final List<StaffServiceRequest> requests;
  final ValueChanged<StaffServiceRequestUpdate> onUpdateRequest;
  final VoidCallback onRefresh;
  final bool isLoading;
  final String? errorMessage;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('$locationName table service'),
        actions: [
          IconButton(
            tooltip: 'Refresh table service',
            onPressed: isLoading ? null : onRefresh,
            icon: const Icon(Icons.refresh),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (isLoading) const LinearProgressIndicator(),
            if (errorMessage case final message?)
              MaterialBanner(
                leading: const Icon(Icons.lock_outline),
                content: Text(message),
                actions: [
                  TextButton(onPressed: onRefresh, child: const Text('Retry')),
                ],
              ),
            Expanded(
              child: LayoutBuilder(
                builder: (context, constraints) {
                  final assignmentPanel = _AssignmentPanel(
                    assignments: assignments,
                  );
                  final requestPanel = _RequestPanel(
                    requests: requests,
                    onUpdate: onUpdateRequest,
                  );
                  if (constraints.maxWidth >= 900) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Expanded(child: assignmentPanel),
                        const VerticalDivider(width: 1),
                        Expanded(flex: 2, child: requestPanel),
                      ],
                    );
                  }
                  return ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      assignmentPanel,
                      const SizedBox(height: 24),
                      requestPanel,
                    ],
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AssignmentPanel extends StatelessWidget {
  const _AssignmentPanel({required this.assignments});

  final List<StaffTableAssignment> assignments;

  @override
  Widget build(BuildContext context) {
    final active = assignments
        .where((assignment) => assignment.active)
        .toList();
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Active table assignments',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 12),
          if (active.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(18),
                child: Text('No active table assignments.'),
              ),
            )
          else
            for (final assignment in active)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.table_restaurant),
                  title: Text(assignment.tableLabel),
                  subtitle: Text(
                    assignment.assignedStaffNames.isEmpty
                        ? 'No staff assigned'
                        : assignment.assignedStaffNames.join(', '),
                  ),
                ),
              ),
        ],
      ),
    );
  }
}

class _RequestPanel extends StatelessWidget {
  const _RequestPanel({required this.requests, required this.onUpdate});

  final List<StaffServiceRequest> requests;
  final ValueChanged<StaffServiceRequestUpdate> onUpdate;

  @override
  Widget build(BuildContext context) {
    final visible =
        requests
            .where(
              (request) =>
                  request.status == StaffServiceRequestStatus.open ||
                  request.status == StaffServiceRequestStatus.claimed,
            )
            .toList()
          ..sort((a, b) => a.createdAt.compareTo(b.createdAt));
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Open service requests',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 12),
          if (visible.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(18),
                child: Text('No open service requests.'),
              ),
            )
          else
            for (final request in visible)
              _ServiceRequestCard(request: request, onUpdate: onUpdate),
        ],
      ),
    );
  }
}

class _ServiceRequestCard extends StatelessWidget {
  const _ServiceRequestCard({required this.request, required this.onUpdate});

  final StaffServiceRequest request;
  final ValueChanged<StaffServiceRequestUpdate> onUpdate;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${request.tableLabel} • ${request.type.label}',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                Chip(label: Text(request.status.label)),
              ],
            ),
            if (request.note?.trim().isNotEmpty == true) ...[
              const SizedBox(height: 6),
              Text(request.note!.trim()),
            ],
            if (request.claimedByName case final name?) ...[
              const SizedBox(height: 6),
              Text('Claimed by $name'),
            ],
            const SizedBox(height: 12),
            Align(
              alignment: Alignment.centerRight,
              child: request.canClaim
                  ? FilledButton.tonal(
                      onPressed: () => onUpdate(
                        StaffServiceRequestUpdate(
                          requestId: request.id,
                          action: StaffServiceRequestAction.claim,
                        ),
                      ),
                      child: const Text('Claim request'),
                    )
                  : FilledButton(
                      onPressed: request.canHandle
                          ? () => onUpdate(
                              StaffServiceRequestUpdate(
                                requestId: request.id,
                                action: StaffServiceRequestAction.handle,
                              ),
                            )
                          : null,
                      child: const Text('Mark handled'),
                    ),
            ),
          ],
        ),
      ),
    );
  }
}
