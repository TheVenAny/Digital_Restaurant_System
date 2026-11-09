import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'location_operations_models.dart';

class LocationOperationsScreen extends StatefulWidget {
  const LocationOperationsScreen({
    required this.operations,
    required this.onSave,
    this.isSaving = false,
    this.errorMessage,
    super.key,
  });

  final LocationOperationsSnapshot operations;
  final ValueChanged<LocationOperationsDraft> onSave;
  final bool isSaving;
  final String? errorMessage;

  @override
  State<LocationOperationsScreen> createState() =>
      _LocationOperationsScreenState();
}

class _LocationOperationsScreenState extends State<LocationOperationsScreen> {
  final _formKey = GlobalKey<FormState>();
  late LocationServiceAvailability _availability;
  late Set<LocationServiceMode> _serviceModes;
  late List<DailyOperatingHours> _hours;
  late final TextEditingController _capacityController;

  @override
  void initState() {
    super.initState();
    _availability = widget.operations.availability;
    _serviceModes = {...widget.operations.serviceModes};
    _hours = [...widget.operations.hours];
    _capacityController = TextEditingController(
      text: '${widget.operations.maxConcurrentOrders}',
    );
  }

  @override
  void dispose() {
    _capacityController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('${widget.operations.locationName} operations'),
      ),
      body: SafeArea(
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1000),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Service availability',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<LocationServiceAvailability>(
                      key: const Key('location-availability'),
                      initialValue: _availability,
                      decoration: const InputDecoration(
                        labelText: 'Current availability',
                        border: OutlineInputBorder(),
                      ),
                      items: [
                        for (final value in LocationServiceAvailability.values)
                          DropdownMenuItem(
                            value: value,
                            child: Text(value.label),
                          ),
                      ],
                      onChanged: widget.isSaving
                          ? null
                          : (value) {
                              if (value != null) {
                                setState(() => _availability = value);
                              }
                            },
                    ),
                    const SizedBox(height: 22),
                    Text(
                      'Service modes',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 6),
                    Card(
                      child: Column(
                        children: [
                          for (final mode in LocationServiceMode.values)
                            SwitchListTile(
                              key: Key('service-mode-${mode.wireName}'),
                              title: Text(mode.label),
                              value: _serviceModes.contains(mode),
                              onChanged: widget.isSaving
                                  ? null
                                  : (enabled) {
                                      setState(() {
                                        if (enabled) {
                                          _serviceModes.add(mode);
                                        } else {
                                          _serviceModes.remove(mode);
                                        }
                                      });
                                    },
                            ),
                        ],
                      ),
                    ),
                    if (_serviceModes.isEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          'Select at least one service mode.',
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.error,
                          ),
                        ),
                      ),
                    const SizedBox(height: 22),
                    TextFormField(
                      key: const Key('order-capacity'),
                      controller: _capacityController,
                      decoration: const InputDecoration(
                        labelText: 'Maximum concurrent orders',
                        border: OutlineInputBorder(),
                      ),
                      keyboardType: TextInputType.number,
                      inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                      validator: (value) {
                        final capacity = int.tryParse(value ?? '');
                        if (capacity == null || capacity < 1) {
                          return 'Enter a capacity of at least 1.';
                        }
                        return null;
                      },
                    ),
                    const SizedBox(height: 22),
                    Text(
                      'Operating hours',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 8),
                    for (final (index, day) in _hours.indexed)
                      _OperatingHoursRow(
                        day: day,
                        enabled: !widget.isSaving,
                        onChanged: (updated) {
                          setState(() => _hours[index] = updated);
                        },
                      ),
                    if (widget.errorMessage case final message?) ...[
                      const SizedBox(height: 12),
                      Text(
                        message,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                    const SizedBox(height: 22),
                    FilledButton.icon(
                      onPressed: widget.isSaving ? null : _save,
                      icon: widget.isSaving
                          ? const SizedBox.square(
                              dimension: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.save_outlined),
                      label: const Text('Save location operations'),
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

  void _save() {
    if (!_formKey.currentState!.validate() || _serviceModes.isEmpty) return;
    widget.onSave(
      LocationOperationsDraft(
        availability: _availability,
        serviceModes: _serviceModes,
        hours: _hours,
        maxConcurrentOrders: int.parse(_capacityController.text),
      ),
    );
  }
}

class _OperatingHoursRow extends StatelessWidget {
  const _OperatingHoursRow({
    required this.day,
    required this.enabled,
    required this.onChanged,
  });

  final DailyOperatingHours day;
  final bool enabled;
  final ValueChanged<DailyOperatingHours> onChanged;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        child: Row(
          children: [
            SizedBox(
              width: 100,
              child: Text(
                day.day,
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
            Switch(
              value: !day.closed,
              onChanged: enabled
                  ? (isOpen) => onChanged(day.copyWith(closed: !isOpen))
                  : null,
            ),
            const SizedBox(width: 8),
            if (day.closed)
              const Expanded(child: Text('Closed'))
            else ...[
              Expanded(
                child: OutlinedButton(
                  onPressed: enabled
                      ? () => _pickTime(context, day.opensAt, true)
                      : null,
                  child: Text('Opens ${day.opensAt.formatted}'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
                  onPressed: enabled
                      ? () => _pickTime(context, day.closesAt, false)
                      : null,
                  child: Text('Closes ${day.closesAt.formatted}'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Future<void> _pickTime(
    BuildContext context,
    LocalTime initial,
    bool opening,
  ) async {
    final selected = await showTimePicker(
      context: context,
      initialTime: TimeOfDay(hour: initial.hour, minute: initial.minute),
    );
    if (selected == null) return;
    final time = LocalTime(selected.hour, selected.minute);
    onChanged(
      opening ? day.copyWith(opensAt: time) : day.copyWith(closesAt: time),
    );
  }
}
