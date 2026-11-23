import 'package:flutter/material.dart';

import 'dining_models.dart';
import 'table_access_notice.dart';

class DiningServiceRequestScreen extends StatefulWidget {
  const DiningServiceRequestScreen({
    required this.session,
    required this.onSubmit,
    this.onBack,
    this.isSubmitting = false,
    this.successMessage,
    this.errorMessage,
    this.updates,
    super.key,
  });

  final DiningTableSession session;
  final ValueChanged<DiningServiceRequestDraft> onSubmit;
  final VoidCallback? onBack;
  final bool isSubmitting;
  final String? successMessage;
  final String? errorMessage;
  final Stream<DiningServiceRequestUpdate>? updates;

  @override
  State<DiningServiceRequestScreen> createState() =>
      _DiningServiceRequestScreenState();
}

class _DiningServiceRequestScreenState
    extends State<DiningServiceRequestScreen> {
  final _formKey = GlobalKey<FormState>();
  final _noteController = TextEditingController();
  DiningServiceRequestType _type = DiningServiceRequestType.server;

  @override
  void dispose() {
    _noteController.dispose();
    super.dispose();
  }

  void _submit() {
    if (!_formKey.currentState!.validate()) {
      return;
    }
    widget.onSubmit(
      DiningServiceRequestDraft(type: _type, note: _noteController.text),
    );
  }

  @override
  Widget build(BuildContext context) {
    final enabled = widget.session.canUseDigitalService && !widget.isSubmitting;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Request assistance'),
        leading: widget.onBack == null
            ? null
            : IconButton(
                tooltip: 'Back to dine-in menu',
                onPressed: widget.onBack,
                icon: const Icon(Icons.arrow_back),
              ),
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 680),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      '${widget.session.locationName} • ${widget.session.tableLabel}',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    if (!widget.session.canUseDigitalService) ...[
                      const SizedBox(height: 14),
                      TableAccessNotice(session: widget.session),
                    ],
                    const SizedBox(height: 18),
                    Text(
                      'How can we help?',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 10),
                    DropdownButtonFormField<DiningServiceRequestType>(
                      initialValue: _type,
                      decoration: const InputDecoration(
                        labelText: 'Request type',
                        border: OutlineInputBorder(),
                      ),
                      items: [
                        for (final type in DiningServiceRequestType.values)
                          DropdownMenuItem(
                            value: type,
                            child: Text(type.label),
                          ),
                      ],
                      onChanged: enabled
                          ? (value) => setState(() => _type = value ?? _type)
                          : null,
                    ),
                    const SizedBox(height: 14),
                    TextFormField(
                      controller: _noteController,
                      enabled: enabled,
                      minLines: 3,
                      maxLines: 5,
                      maxLength: 500,
                      decoration: const InputDecoration(
                        labelText: 'Details (optional)',
                        hintText: 'Add anything the server should know.',
                        border: OutlineInputBorder(),
                      ),
                      validator: (value) => (value?.length ?? 0) > 500
                          ? 'Keep the note to 500 characters or fewer.'
                          : null,
                    ),
                    if (widget.successMessage case final success?) ...[
                      const SizedBox(height: 10),
                      _ResultMessage(
                        icon: Icons.check_circle_outline,
                        message: success,
                        isError: false,
                      ),
                    ],
                    if (widget.errorMessage case final error?) ...[
                      const SizedBox(height: 10),
                      _ResultMessage(
                        icon: Icons.error_outline,
                        message: error,
                        isError: true,
                      ),
                    ],
                    if (widget.updates case final updates?) ...[
                      const SizedBox(height: 10),
                      StreamBuilder<DiningServiceRequestUpdate>(
                        stream: updates,
                        builder: (context, snapshot) {
                          final update = snapshot.data;
                          if (update == null ||
                              update.tableId != widget.session.tableId) {
                            return const SizedBox.shrink();
                          }
                          return _ResultMessage(
                            icon: Icons.sync,
                            message: update.statusMessage,
                            isError: false,
                          );
                        },
                      ),
                    ],
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      onPressed: enabled ? _submit : null,
                      icon: widget.isSubmitting
                          ? const SizedBox.square(
                              dimension: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.notifications_active_outlined),
                      label: Text(
                        widget.isSubmitting
                            ? 'Sending request…'
                            : 'Notify staff',
                      ),
                    ),
                    const SizedBox(height: 10),
                    const Text(
                      'Your request stays open until staff claim or handle it.',
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _ResultMessage extends StatelessWidget {
  const _ResultMessage({
    required this.icon,
    required this.message,
    required this.isError,
  });

  final IconData icon;
  final String message;
  final bool isError;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: isError ? scheme.errorContainer : scheme.primaryContainer,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            Icon(icon),
            const SizedBox(width: 8),
            Expanded(child: Text(message)),
          ],
        ),
      ),
    );
  }
}
