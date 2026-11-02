import 'package:flutter/material.dart';

import 'locations/locations.dart';
import 'menu/menu.dart';

/// Presentation-only location and menu flow for T021.
///
/// T023 will provide the REST-backed state and live refresh integration.
class CustomerBrowseFlow extends StatefulWidget {
  const CustomerBrowseFlow({
    required this.locations,
    required this.menusByLocationId,
    this.onMenuItemSelected,
    super.key,
  });

  final List<RestaurantLocation> locations;
  final Map<String, List<CustomerMenuItem>> menusByLocationId;
  final ValueChanged<CustomerMenuItem>? onMenuItemSelected;

  @override
  State<CustomerBrowseFlow> createState() => _CustomerBrowseFlowState();
}

class _CustomerBrowseFlowState extends State<CustomerBrowseFlow> {
  RestaurantLocation? _selectedLocation;

  @override
  Widget build(BuildContext context) {
    final location = _selectedLocation;
    if (location == null) {
      return LocationSelectionScreen(
        locations: widget.locations,
        onLocationSelected: (selection) {
          setState(() => _selectedLocation = selection);
        },
      );
    }

    return MenuBrowserScreen(
      location: location,
      items: widget.menusByLocationId[location.id] ?? const [],
      onChangeLocation: () => setState(() => _selectedLocation = null),
      onItemSelected: widget.onMenuItemSelected,
    );
  }
}
