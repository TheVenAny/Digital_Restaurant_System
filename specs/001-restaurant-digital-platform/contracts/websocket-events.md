# WebSocket Event Contract

## Connection and Authorization

- Connect to `/api/v1/events` over `wss://` in deployed environments.
- Authenticate with the same short-lived staff/customer bearer identity used by REST. Do not put long-lived credentials in a query string.
- Guest trackers exchange their private order token in the `X-Order-Access-Token` header at
  `POST /orders/{orderId}/tracking/events-token`. The returned five-minute credential grants
  event access to that order and uses a separate audience from regular API credentials.
- The server authorizes each subscription against the order owner or the staff member's current role and location grants. A client cannot subscribe to an arbitrary location or order by identifier alone.
- REST remains the source for initial state and recovery. WebSocket events are notifications of committed state changes, not the only copy of business data.

## Client Messages

### Subscribe

```json
{
  "type": "subscribe",
  "requestId": "client-generated-id",
  "resource": {
    "kind": "order",
    "id": "order-id"
  },
  "afterEventId": "optional-last-seen-event-id"
}
```

`resource.kind` is `order`, `staff_queue`, `service_requests`, or `location_operations`. Staff queue and operations subscriptions require an active grant for that location. Order subscriptions require order ownership or location authorization.

### Unsubscribe

```json
{
  "type": "unsubscribe",
  "requestId": "client-generated-id",
  "subscriptionId": "server-issued-id"
}
```

The server may return a subscription error for invalid input, revoked access, or an unavailable replay cursor. The client must reload the current authorized resource over REST when replay is unavailable.

## Server Event Envelope

```json
{
  "eventId": "server-generated-monotonic-or-opaque-id",
  "eventType": "order.status_changed",
  "occurredAt": "2026-10-26T18:30:00Z",
  "resource": {
    "kind": "order",
    "id": "order-id",
    "locationId": "location-id"
  },
  "data": {
    "status": "preparing",
    "estimatedFulfillmentAt": "2026-10-26T18:45:00Z"
  }
}
```

## Event Types

| Event type | Audience | Data |
|---|---|---|
| `table.assignment_changed` | The assigned service staff member | Table identifier and label, assignment identifier, staff member, and assignment status |
| `order.created` | Authorized location staff | Order identifier, fulfillment method, due time |
| `order.status_changed` | Order customer and authorized location staff | Current status and optional revised estimate |
| `order.payment_changed` | Order customer and authorized location staff as appropriate | Payment outcome, not card data |
| `order.availability_changed` | Affected customer and authorized staff | Changed item/time and available next action |
| `service_request.created` | Assigned service staff | Request and table identifiers, request type, open status, and created time |
| `service_request.updated` | Customer at the table and assigned service staff | Request state and responsible staff where appropriate |
| `inventory.low_stock` | Authorized managers for the location | Ingredient, location, remaining quantity, threshold |
| `location.availability_changed` | Customers viewing the location and authorized staff | Service availability and updated time |
| `location.position_changed` | Customers viewing that truck and authorized staff | Coordinates, update time, stale flag |

## Delivery and Recovery Rules

- Emit events only after the corresponding database transaction commits.
- Table-assignment and new service-request records are written to the event ledger and outbox in the same transaction as the assignment or request. The outbox relay publishes them only after commit.
- Service-request subscriptions remain location-authorized, and assignment/request events are delivered only when their `recipientStaffId` matches the authenticated staff identity.
- Include a stable event identifier; clients deduplicate repeated delivery by `eventId`.
- Preserve event order per resource. Clients tolerate reconnects and duplicate events.
- Event records and their outbox rows are committed in the same PostgreSQL transaction as the business change. A relay publishes committed outbox records to Redis; failed publications remain pending for retry.
- On reconnect, client fetches authoritative REST state and may request events after its last event identifier. The server replays from PostgreSQL; if the cursor is unknown, outside the resource scope, or the replay range exceeds the limit, it explicitly signals that the client must refresh.
- Redis may fan events out between API instances, but event creation and core order state remain durable in PostgreSQL.
- Subscription authorization fails closed when no authorization provider is configured. Expired credentials, revoked staff access, and failed authorization close or revoke affected subscriptions. Never broadcast payment secrets, full contact details, or data outside the caller's permissions.
