# Quickstart: Validate the Restaurant Digital Platform

This guide defines end-to-end checks for the implementation. It is not a substitute for the [REST contract](./contracts/openapi.yaml), [WebSocket contract](./contracts/websocket-events.md), or [data model](./data-model.md).

## Prerequisites

- Docker Engine and Docker Compose
- Flutter stable channel with web support
- Python 3.x and the project's selected environment/package manager
- A configured payment provider sandbox, email/SMS test sink, and map/location test fixture; no production credentials are needed for local validation

## Start the Local Stack

From the repository root, start the API, PostgreSQL, Redis, and client dependencies using the checked-in Compose configuration:

```sh
docker compose up --build
```

In a second terminal, run the backend suite and Flutter client tests:

```sh
python -m pytest backend/tests
cd client/flutter && flutter test
```

Run the Flutter web client in a browser using the API base URL configured for the local stack:

```sh
cd client/flutter && flutter run -d chrome
```

Expected baseline: API health check succeeds, database migrations complete, tests pass, and the client can load the location list and location-specific menu.

## End-to-End Scenarios

1. **Pickup order and tracking**: Select an open restaurant or truck; add an available item and valid options; submit with the payment sandbox. Verify the displayed total, fulfillment location, estimate, accepted status, and visible order tracker. Select email or text updates and verify a status update reaches the selected channel. Advance the order as authorized staff and verify the customer sees each change within one minute.
2. **Retry safety and payment failure**: Submit the same checkout twice using the same idempotency key. Verify one order/payment attempt is created. Simulate a declined or delayed provider result; verify the order is not shown as paid/accepted and the customer receives a recoverable outcome.
3. **Truck status**: Update a truck's service status and coordinates as authorized staff. Verify the customer sees the update; advance the test clock beyond 15 minutes without another location report and verify the location is labeled stale and not presented as confirmed for a new order.
4. **Delivery availability**: Configure an in-area and out-of-area address. Verify the service-area response and that an unavailable delivery option is rejected before payment with pickup alternatives where available.
5. **Dine-in assistance and payment**: Activate a table, submit a table-linked order, then create a service request. Verify authorized staff see the correct table and that an unclaimed request remains open until handled. Review and settle the open bill with and without an optional tip; verify the resulting total and settled state.
6. **Role and location access**: Sign in as staff assigned to one location and attempt a manager-only action and an operation at an unassigned location. Verify both are denied without exposing restricted records.
7. **Staff-entered orders**: Record a phone or in-person order at a location and verify it appears in that location's queue with the correct fulfillment mode and status workflow.
8. **Inventory and menu availability**: Lower an ingredient below its threshold at one location. Verify a manager alert and item availability change at that location only.
9. **Preferences, history, and rewards**: Set a dietary preference and verify the menu shows preference matches separately from allergen guarantees. Complete an eligible order, verify it appears in account history, apply an eligible reward to a later order, and verify its effect in the pre-payment total.

For measurable acceptance, repeat the matching scenarios in the feature spec and record the timed completion, status propagation, and staff request visibility results against the stated thresholds.
