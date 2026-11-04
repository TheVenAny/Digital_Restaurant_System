import 'package:flutter/material.dart';

import 'dining_models.dart';
import 'table_access_notice.dart';

class TableIdentificationScreen extends StatefulWidget {
  const TableIdentificationScreen({
    required this.onIdentifyTable,
    this.session,
    this.isLoading = false,
    super.key,
  });

  final ValueChanged<String> onIdentifyTable;
  final DiningTableSession? session;
  final bool isLoading;

  @override
  State<TableIdentificationScreen> createState() =>
      _TableIdentificationScreenState();
}

class _TableIdentificationScreenState extends State<TableIdentificationScreen> {
  final _formKey = GlobalKey<FormState>();
  final _tableCodeController = TextEditingController();

  @override
  void dispose() {
    _tableCodeController.dispose();
    super.dispose();
  }

  void _submit() {
    if (!_formKey.currentState!.validate()) {
      return;
    }
    widget.onIdentifyTable(_tableCodeController.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Dine in')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 560),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Icon(
                    Icons.table_restaurant_outlined,
                    size: 54,
                    color: Theme.of(context).colorScheme.primary,
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Find your table',
                    style: Theme.of(context).textTheme.headlineSmall,
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Enter the table code shown on your table to view the menu, '
                    'order, request help, and review your bill.',
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 20),
                  Form(
                    key: _formKey,
                    child: TextFormField(
                      controller: _tableCodeController,
                      enabled: !widget.isLoading,
                      textCapitalization: TextCapitalization.characters,
                      textInputAction: TextInputAction.done,
                      onFieldSubmitted: (_) => _submit(),
                      decoration: const InputDecoration(
                        labelText: 'Table code',
                        hintText: 'Example: A12',
                        border: OutlineInputBorder(),
                      ),
                      validator: (value) {
                        final code = value?.trim() ?? '';
                        if (code.isEmpty) {
                          return 'Enter the table code.';
                        }
                        if (code.length > 64) {
                          return 'The table code is too long.';
                        }
                        return null;
                      },
                    ),
                  ),
                  const SizedBox(height: 14),
                  FilledButton.icon(
                    onPressed: widget.isLoading ? null : _submit,
                    icon: widget.isLoading
                        ? const SizedBox.square(
                            dimension: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.arrow_forward),
                    label: Text(
                      widget.isLoading ? 'Checking table…' : 'Continue',
                    ),
                  ),
                  if (widget.session case final session?
                      when !session.canUseDigitalService) ...[
                    const SizedBox(height: 20),
                    TableAccessNotice(session: session),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
