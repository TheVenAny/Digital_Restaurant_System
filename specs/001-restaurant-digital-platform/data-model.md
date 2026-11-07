# Data Model: Restaurant Digital Platform

## Conventions

- Persist timestamps in UTC and retain each location's IANA time zone for hours, scheduled fulfillment, and display.
- Use opaque identifiers for externally exposed records.
- Store money as integer minor units with an ISO 4217 currency code; calculate totals on the server.
- Treat PostgreSQL as the source of truth. Redis data is disposable and must be reconstructible.
- Keep location ownership explicit for operational records so menu, stock, staff access, and orders cannot leak across locations.

## Entities

### Customer

- `id`, optional `email`, optional verified `phone`, optional display name, `created_at`, `updated_at`
- Account is optional. Guest checkout records the minimum contact details needed for fulfillment and chosen updates.
- Relationships: zero or more orders, dietary preferences, notification preferences, and one rewards account if enrolled.
- Validation: at least one contact channel is required when customer-selected email/text updates or delivery communications require it. Do not store payment card details.

### StaffAccount, Role, Permission, StaffLocation

- `StaffAccount`: `id`, unique login identifier, credential/identity-provider reference, status, created/updated timestamps.
- `Role`: `id`, name, permission set.
- `Permission`: stable action identifier (for example, `order.update_status`, `menu.manage`, `staff.manage`, `inventory.manage`).
- `StaffLocation`: staff account, location, role, grantor, grant time, optional revocation time.
- Relationships: one staff account may have access to multiple locations; permissions are evaluated for both role and assigned location on every protected operation.
- Validation: only an authorized manager can grant/revoke access; revocation takes effect for subsequent requests and subscriptions.

### Location

- `id`, name, type (`restaurant` or `food_truck`), time zone, address or current coordinates, service area, contact details, active state.
- Related service modes (`dine_in`, `pickup`, `delivery`) and location-specific hours/capacity rules. Delivery uses a configured radius in kilometers around the location and requires destination coordinates with the submitted address. Scheduled orders use weekly local-time opening intervals such as `{"monday":[{"open":"09:00","close":"17:00"}]}` and 15-minute slots; a nullable per-slot capacity means no configured cap.
- Truck operational state includes last confirmed coordinates, `location_updated_at`, service availability, and availability update time.
- Validation: a truck display is stale when its latest location update is older than 15 minutes. A stale truck cannot be represented as currently confirmed for a new order.
- Validation: delivery and scheduled-order checks fail closed when the required radius or operating hours are not configured. Delivery is rejected if the address or coordinates are missing or outside the configured radius.

### MenuItem, MenuOption, MenuItemLocation, MenuIngredient

- `MenuItem`: `id`, name, description, base price, active state, nutrition values (nullable), declared dietary attributes, allergen/ingredient disclosures, timestamps.
- `MenuOption`: `id`, menu item, name, required/optional flag, min/max selections, choices and any price adjustments.
- `MenuItemLocation`: menu item, location, local price override (optional), availability, effective schedule.
- `MenuIngredient`: menu item, ingredient, quantity consumed per item.
- Validation: options enforce selection cardinality and available choices. Preference matching is informational, never an allergen-safety guarantee. Missing nutrition/allergen data remains explicitly unknown.

### Ingredient, InventoryBalance, InventoryMovement

- `Ingredient`: `id`, name, unit of measure, active state.
- `InventoryBalance`: ingredient, location, current quantity, low-stock threshold, updated timestamp.
- `InventoryMovement`: `id`, ingredient, location, signed quantity delta, reason (`receipt`, `order_use`, `adjustment`, `waste`), optional order reference, actor, timestamp.
- Validation: balance cannot be negative unless an explicitly authorized adjustment workflow permits it. Stock changes and order-use movements are recorded transactionally. Low-stock notification is raised when the balance falls below the configured threshold.

### Order, OrderItem, OrderStatusUpdate

- `Order`: `id`, customer/guest reference, source (`web`, `dine_in`, `phone`, `in_person`), location, fulfillment method, optional table, requested and confirmed fulfillment times, service address when delivery applies, status, subtotal/discount/tax/fees/tip/total, currency, estimate, creation/update timestamps.
- Guest tracking uses a high-entropy, short-lived access capability returned only at submission; the order ID is never sufficient authorization by itself.
- `OrderItem`: `id`, order, menu item reference plus immutable item name/price snapshot, quantity, selected options and price snapshots, line total, notes, and applicable ingredient-use snapshot.
- `OrderStatusUpdate`: `id`, order, previous/new status, actor/system source, estimate if revised, timestamp, customer-visible flag.
- Relationships: one order has one fulfillment location and one or more items; payment attempts and status updates reference the order.
- Validation: location is open and available for the requested mode/time; current item availability and prices are revalidated before payment; order creation accepts an idempotency key unique per customer/session. Paid online orders are accepted only after confirmed payment. A status transition must be valid for the order's fulfillment method. Scheduled orders must fit location hours and capacity.
- State progression: `pending_payment` → `accepted` → `preparing` → `ready_for_pickup` or `out_for_delivery` → `fulfilled`. `cancelled` is allowed only where policy permits. Dine-in and staff-entered orders may use their own valid payment/fulfillment transitions.

### Payment

- `Payment`: `id`, order, provider, provider payment reference, amount, currency, status (`requires_action`, `authorized`, `paid`, `failed`, `refunded`, `partially_refunded`), timestamps, idempotency reference.
- Validation: payment amounts match the server-calculated order total. Provider webhooks are authenticated, replay-safe, and idempotently applied. Persist only provider references and outcome metadata, never full card data.

### DiningTable, TableAssignment, ServiceRequest

- `DiningTable`: `id`, restaurant location, table label, active state.
- `TableAssignment`: `id`, table, assigned staff member(s), active interval.
- `ServiceRequest`: `id`, table, request type, optional note, status (`open`, `claimed`, `handled`, `cancelled`), assigned/claiming staff, timestamps.
- Validation: table orders and assistance requests require an active table/session. Unclaimed requests remain open and visible to authorized assigned service staff; they are never silently completed.

### CustomerPreference, NotificationPreference, NotificationDelivery

- `CustomerPreference`: customer, preference key/value, update time.
- `NotificationPreference`: customer/order, allowed channel (`email`, `text`), verified destination reference, consent state, timestamps.
- `NotificationDelivery`: `id`, order, event type, channel, provider reference, status, attempts, last error category, timestamps.
- Validation: send only through selected, consented channels. The order tracker remains available regardless of notification choice. Delivery retries must not produce duplicate customer-visible messages for the same event/channel.

### RewardAccount, Reward, RewardLedgerEntry

- `RewardAccount`: customer, points balance, enrollment state.
- `Reward`: `id`, name, eligibility, value/type, validity period, active state.
- `RewardLedgerEntry`: account, order, reward, signed points/value change, reason, timestamp.
- Validation: reward eligibility and balance are checked server-side and revalidated at checkout. The order summary displays the applied benefit before payment; ledger updates are idempotent and linked to the order.

## Cross-Entity Invariants

1. An order, its menu availability, and inventory effects are scoped to its selected location.
2. A successful payment event and order acceptance are applied consistently and idempotently; uncertain client retries cannot create duplicate orders or charges.
3. Staff access requires both an allowed role permission and an active assignment to the relevant location.
4. Customer preference matching cannot imply verified allergen safety.
5. Location-local schedules are converted to UTC for persistence and compared in the location's configured time zone.
