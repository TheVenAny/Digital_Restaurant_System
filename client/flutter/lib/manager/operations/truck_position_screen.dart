import 'package:flutter/material.dart';

import 'location_operations_models.dart';

class TruckPositionScreen extends StatefulWidget {
  const TruckPositionScreen({
    required this.position,
    required this.onSave,
    required this.onUseDevicePosition,
    this.isSaving = false,
    this.errorMessage,
    this.now = DateTime.now,
    super.key,
  });

  final TruckPositionSnapshot position;
  final ValueChanged<TruckPositionDraft> onSave;
  final VoidCallback onUseDevicePosition;
  final bool isSaving;
  final String? errorMessage;
  final DateTime Function() now;

  @override
  State<TruckPositionScreen> createState() => _TruckPositionScreenState();
}

class _TruckPositionScreenState extends State<TruckPositionScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _latitudeController;
  late final TextEditingController _longitudeController;
  late LocationServiceAvailability _availability;

  @override
  void initState() {
    super.initState();
    _latitudeController = TextEditingController(
      text: '${widget.position.coordinates.latitude}',
    );
    _longitudeController = TextEditingController(
      text: '${widget.position.coordinates.longitude}',
    );
    _availability = widget.position.availability;
  }

  @override
  void dispose() {
    _latitudeController.dispose();
    _longitudeController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final stale = widget.position.isStaleAt(widget.now());
    return Scaffold(
      appBar: AppBar(title: Text('${widget.position.locationName} position')),
      body: SafeArea(
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 760),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (stale)
                      Card(
                        color: Theme.of(context).colorScheme.errorContainer,
                        child: const Padding(
                          padding: EdgeInsets.all(16),
                          child: Row(
                            children: [
                              Icon(Icons.location_off_outlined),
                              SizedBox(width: 10),
                              Expanded(
                                child: Text(
                                  'This truck location is stale. Confirm its position before presenting it as current.',
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    const SizedBox(height: 12),
                    Text(
                      'Truck coordinates',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextFormField(
                            key: const Key('truck-latitude'),
                            controller: _latitudeController,
                            decoration: const InputDecoration(
                              labelText: 'Latitude',
                              border: OutlineInputBorder(),
                            ),
                            keyboardType: const TextInputType.numberWithOptions(
                              signed: true,
                              decimal: true,
                            ),
                            validator: (value) => _coordinateError(
                              value,
                              minimum: -90,
                              maximum: 90,
                              label: 'latitude',
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: TextFormField(
                            key: const Key('truck-longitude'),
                            controller: _longitudeController,
                            decoration: const InputDecoration(
                              labelText: 'Longitude',
                              border: OutlineInputBorder(),
                            ),
                            keyboardType: const TextInputType.numberWithOptions(
                              signed: true,
                              decimal: true,
                            ),
                            validator: (value) => _coordinateError(
                              value,
                              minimum: -180,
                              maximum: 180,
                              label: 'longitude',
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: widget.isSaving
                          ? null
                          : widget.onUseDevicePosition,
                      icon: const Icon(Icons.my_location),
                      label: const Text('Use device position'),
                    ),
                    const SizedBox(height: 18),
                    DropdownButtonFormField<LocationServiceAvailability>(
                      key: const Key('truck-availability'),
                      initialValue: _availability,
                      decoration: const InputDecoration(
                        labelText: 'Service availability',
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
                          : const Icon(Icons.location_on_outlined),
                      label: const Text('Update truck position'),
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

  String? _coordinateError(
    String? value, {
    required double minimum,
    required double maximum,
    required String label,
  }) {
    final parsed = double.tryParse(value ?? '');
    if (parsed == null || parsed < minimum || parsed > maximum) {
      return 'Enter a valid $label.';
    }
    return null;
  }

  void _save() {
    if (!_formKey.currentState!.validate()) return;
    widget.onSave(
      TruckPositionDraft(
        coordinates: GeoCoordinates(
          latitude: double.parse(_latitudeController.text),
          longitude: double.parse(_longitudeController.text),
        ),
        availability: _availability,
      ),
    );
  }
}
