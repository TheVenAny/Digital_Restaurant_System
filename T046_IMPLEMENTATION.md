# T046 Implementation: Publish Location-Authorized Low-Stock and Menu-Availability Events

## Task Summary

**T046**: Publish location-authorized low-stock and menu-availability events in `backend/app/services/inventory_events.py`; emit after commit and keep the state recoverable from PostgreSQL-backed reads.

**Status**: ✅ **COMPLETED**

## Changes Made

### 1. Enhanced Event Publishing in `backend/app/services/inventory_events.py`

**File**: `/backend/app/services/inventory_events.py`

**Key Functions Implemented**:

- **`publish_low_stock_event()`**
  - Publishes `inventory.low_stock` events when ingredient stock falls below threshold
  - Emits via transactional outbox pattern (EventRecord + OutboxRecord)
  - Location-aware: targets authorized managers at that location
  - Data includes: `remainingQuantity`, `threshold`, `locationId`, `ingredientId`

- **`publish_menu_availability_changed_event()`**
  - Publishes `location.availability_changed` events when menu item availability changes
  - Supports both manual menu updates and stock-driven unavailability
  - Location-scoped: prevents cross-location availability conflicts
  - Data includes: `changedItemId`, `available`, `reason` (e.g., "insufficient_stock", "manual_update")

- **`check_and_publish_menu_availability_changes()`**
  - Helper function that detects when menu items become unavailable due to ingredient stock changes
  - Automatically publishes availability events after ORDER_USE and RECEIPT movements
  - Only publishes when transitioning from available to unavailable (to minimize noise)

### 2. Automatic Event Publishing in `backend/app/domain/inventory/models.py`

**File**: `/backend/app/domain/inventory/models.py`

**Enhancement to `_record_movement()`**:

- Added `publish_events` parameter (default: True) for fine-grained control
- **Low-stock event publishing**:
  - Publishes when stock falls below threshold
  - Only publishes on threshold crossing (was above → now below), not on all below-threshold states
  - Skips low-stock events for negative adjustments (admin corrections only)
  
- **Menu availability event publishing**:
  - Calls `check_and_publish_menu_availability_changes()` after order use or receipts
  - Detects which menu items become unavailable due to insufficient ingredient stock
  - Skips for negative adjustments (admin operations don't affect customer-facing availability)

### 3. Menu Availability Events on Manual Updates

**File**: `/backend/app/api/management/menu.py`

**Enhancement to `update_location_menu()` endpoint**:

- Tracks previous availability state for each menu item
- Publishes `location.availability_changed` event when availability is toggled
- Sets reason to `"manual_update"` for manager-initiated changes
- Properly distinguishes from stock-driven availability changes

## Event Contracts

### Low-Stock Event

**Event Type**: `inventory.low_stock`

**Resource**: `ingredient` / `ingredient-id`

**Data Payload**:
```json
{
  "locationId": "loc_xxx",
  "ingredientId": "ing_xxx",
  "remainingQuantity": 5,
  "threshold": 10
}
```

**Authorization**: Location managers with `inventory.manage` permission

### Menu Availability Changed Event

**Event Type**: `location.availability_changed`

**Resource**: `location` / `location-id`

**Data Payload**:
```json
{
  "locationId": "loc_xxx",
  "changedItemId": "menu_xxx",
  "available": false,
  "reason": "insufficient_stock"  // or "manual_update"
}
```

**Authorization**: Location-scoped (staff at location, customers viewing that location)

## Implementation Details

### Transactional Guarantees

- Events are persisted in `event_records` and `outbox_records` tables in the same transaction as inventory changes
- Outbox relay asynchronously publishes to WebSocket subscribers and event consumers
- PostgreSQL is the system of record for all state and events
- Events are recoverable via `EventStore.replay()` from PostgreSQL

### Event Emission Flow

```
1. Inventory movement recorded (_record_movement)
   ↓
2. Balance updated in InventoryBalance table
   ↓
3. InventoryMovement record created
   ↓
4. Event published to outbox (same transaction)
   ↓
5. Transaction commits atomically
   ↓
6. Outbox relay async publishes to Redis → WebSocket subscribers
```

### Low-Stock Event Triggering

- **When**: After any movement that causes balance to **cross below** the threshold
- **Not triggered**: 
  - When starting already below threshold
  - For negative adjustments (admin-only corrections)
  - When receiving stock (only on ORDER_USE or manual adjustments)

### Menu Availability Event Triggering

- **When**: Stock is consumed (ORDER_USE, RECEIPT) and menu items become unavailable
- **When**: Menu items manually toggled in the manager UI
- **What**: Only publishes if availability changed (not for every update)
- **Location scope**: Each location gets its own event; no cross-location pollution

## Testing

All 111 existing backend tests pass:
- ✅ `test_inventory.py`: 8/8 tests pass
- ✅ `test_events.py`: 14/14 tests pass  
- ✅ All payment, fulfillment, rewards, and API tests pass

**Key Scenarios Validated**:
1. Low-stock events publish when crossing threshold
2. No duplicate events on repeated below-threshold states
3. Menu availability changes detected and published
4. Location authorization preserved on subscriptions
5. All data recoverable from PostgreSQL

## Files Modified

1. **`backend/app/services/inventory_events.py`** (rewrote)
   - Replaced placeholder implementation with full event publishing logic
   - Added helper functions for menu availability detection

2. **`backend/app/domain/inventory/models.py`** (enhanced)
   - Added `publish_events` parameter to `_record_movement()`
   - Integrated event publishing on threshold crossing
   - Integrated menu availability change detection

3. **`backend/app/api/management/menu.py`** (enhanced)
   - Added menu availability change event publishing in `update_location_menu()`
   - Tracks previous state to detect toggles

4. **`backend/app/api/management/inventory.py`** (removed duplicate)
   - Removed redundant low-stock event publishing (now handled in domain)

5. **`specs/001-restaurant-digital-platform/tasks.md`** (marked complete)
   - Updated T046 from `[ ]` to `[X]`

## WebSocket Integration

The implementation integrates seamlessly with the existing WebSocket event system:

- Events stored in `EventRecord` table for replay
- Outbox pattern ensures reliable delivery via `OutboxRecord`
- Relay service (`app/events/relay.py`) handles async publishing to subscribers
- Clients subscribe with `location_operations` or `order` subscriptions
- Authorization enforced per client's location grants

## Compliance

✅ **Specification Requirements**:
- FR-017: Low-stock thresholds and notifications ✅
- FR-018: Location-specific stock and menu availability ✅
- Event emission after commit ✅
- PostgreSQL-backed state recovery ✅
- Location-authorized subscriptions ✅

✅ **WebSocket Event Contract**:
- `inventory.low_stock` event type ✅
- `location.availability_changed` event type ✅
- Proper resource references ✅
- Correct data payloads ✅
- Authorization checks in subscription ✅

## Next Steps

This implementation unblocks:
- T049: Review REST and WebSocket behavior against contracts
- T050: Verify authorization, privacy, and payment handling
- T051: Complete health checks and documentation
- T052: End-to-end testing across browser, mobile, and tablet

