import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../integration/manager_management_models.dart';

class MenuManagementScreen extends StatefulWidget {
  const MenuManagementScreen({
    required this.locationName,
    required this.items,
    required this.onSave,
    this.isSaving = false,
    this.errorMessage,
    super.key,
  });

  final String locationName;
  final List<ManagedMenuItem> items;
  final Future<void> Function(List<ManagedMenuItem> items) onSave;
  final bool isSaving;
  final String? errorMessage;

  @override
  State<MenuManagementScreen> createState() => _MenuManagementScreenState();
}

class _MenuManagementScreenState extends State<MenuManagementScreen> {
  late List<ManagedMenuItem> _items;
  late List<TextEditingController> _priceControllers;

  @override
  void initState() {
    super.initState();
    _replaceItems(widget.items);
  }

  @override
  void didUpdateWidget(covariant MenuManagementScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.items != widget.items && !widget.isSaving) {
      for (final controller in _priceControllers) {
        controller.dispose();
      }
      _replaceItems(widget.items);
    }
  }

  void _replaceItems(List<ManagedMenuItem> value) {
    _items = [...value];
    _priceControllers = [
      for (final item in value)
        TextEditingController(text: '${item.item.price.amountMinor}'),
    ];
  }

  @override
  void dispose() {
    for (final controller in _priceControllers) {
      controller.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('${widget.locationName} menu')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(
              'Menu availability and prices',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 6),
            const Text(
              'Changes apply only to the assigned location. Prices are entered in cents.',
            ),
            const SizedBox(height: 16),
            if (_items.isEmpty)
              const Card(
                child: Padding(
                  padding: EdgeInsets.all(18),
                  child: Text(
                    'No menu items are configured for this location.',
                  ),
                ),
              ),
            for (final (index, managed) in _items.indexed)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        managed.item.name,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      Text(managed.item.id),
                      const SizedBox(height: 12),
                      TextFormField(
                        key: Key('menu-price-${managed.item.id}'),
                        controller: _priceControllers[index],
                        enabled: !widget.isSaving,
                        decoration: InputDecoration(
                          labelText:
                              'Price in cents (${managed.item.price.currency})',
                          border: const OutlineInputBorder(),
                        ),
                        keyboardType: TextInputType.number,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                        ],
                        onChanged: (value) {
                          final amount = int.tryParse(value);
                          if (amount == null) return;
                          _items[index] = managed.copyWith(amountMinor: amount);
                        },
                      ),
                      SwitchListTile(
                        key: Key('menu-available-${managed.item.id}'),
                        contentPadding: EdgeInsets.zero,
                        title: Text(
                          managed.item.available
                              ? 'Available at this location'
                              : 'Unavailable at this location',
                        ),
                        value: managed.item.available,
                        onChanged: widget.isSaving
                            ? null
                            : (available) => setState(
                                () => _items[index] = managed.copyWith(
                                  available: available,
                                ),
                              ),
                      ),
                    ],
                  ),
                ),
              ),
            if (widget.errorMessage case final message?) ...[
              const SizedBox(height: 8),
              Text(
                message,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ],
            const SizedBox(height: 16),
            FilledButton.icon(
              key: const Key('save-manager-menu'),
              onPressed: widget.isSaving || _items.isEmpty ? null : _save,
              icon: widget.isSaving
                  ? const SizedBox.square(
                      dimension: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: const Text('Save menu changes'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _save() async {
    for (final (index, controller) in _priceControllers.indexed) {
      final amount = int.tryParse(controller.text);
      if (amount == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Every menu item needs a valid price.')),
        );
        return;
      }
      _items[index] = _items[index].copyWith(amountMinor: amount);
    }
    await widget.onSave(List.unmodifiable(_items));
  }
}
