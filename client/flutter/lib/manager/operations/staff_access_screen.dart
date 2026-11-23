import 'package:flutter/material.dart';

class StaffAccessScreen extends StatefulWidget {
  const StaffAccessScreen({
    required this.locationId,
    required this.onUpdateAccess,
    this.isSaving = false,
    this.errorMessage,
    this.resultMessage,
    super.key,
  });

  final String locationId;
  final Future<void> Function({
    required String staffId,
    required String role,
    required bool granted,
  })
  onUpdateAccess;
  final bool isSaving;
  final String? errorMessage;
  final String? resultMessage;

  @override
  State<StaffAccessScreen> createState() => _StaffAccessScreenState();
}

class _StaffAccessScreenState extends State<StaffAccessScreen> {
  final _formKey = GlobalKey<FormState>();
  final _staffIdController = TextEditingController();
  final _roleController = TextEditingController(text: 'staff');

  @override
  void dispose() {
    _staffIdController.dispose();
    _roleController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Staff location access')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 680),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Assigned location: ${widget.locationId}',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'Only this location can be selected here. The backend rechecks your staff-management permission before applying a change.',
                    ),
                    const SizedBox(height: 20),
                    TextFormField(
                      key: const Key('managed-staff-id'),
                      controller: _staffIdController,
                      decoration: const InputDecoration(
                        labelText: 'Staff account ID',
                        border: OutlineInputBorder(),
                      ),
                      validator: (value) =>
                          value == null || value.trim().isEmpty
                          ? 'Staff account ID is required'
                          : null,
                    ),
                    const SizedBox(height: 14),
                    TextFormField(
                      key: const Key('managed-staff-role'),
                      controller: _roleController,
                      decoration: const InputDecoration(
                        labelText: 'Location role',
                        helperText: 'For example: staff',
                        border: OutlineInputBorder(),
                      ),
                      validator: (value) =>
                          value == null || value.trim().isEmpty
                          ? 'Role is required'
                          : null,
                    ),
                    if (widget.errorMessage case final message?) ...[
                      const SizedBox(height: 14),
                      Text(
                        message,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                    if (widget.resultMessage case final message?) ...[
                      const SizedBox(height: 14),
                      Text(message, key: const Key('staff-access-result')),
                    ],
                    const SizedBox(height: 22),
                    FilledButton.icon(
                      key: const Key('grant-staff-access'),
                      onPressed: widget.isSaving ? null : () => _submit(true),
                      icon: const Icon(Icons.person_add_alt_1_outlined),
                      label: const Text('Grant location access'),
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      key: const Key('revoke-staff-access'),
                      onPressed: widget.isSaving ? null : () => _submit(false),
                      icon: const Icon(Icons.person_remove_outlined),
                      label: const Text('Revoke location access'),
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

  Future<void> _submit(bool granted) async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    await widget.onUpdateAccess(
      staffId: _staffIdController.text.trim(),
      role: _roleController.text.trim(),
      granted: granted,
    );
  }
}
