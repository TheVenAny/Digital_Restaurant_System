# Quickstart: Validate the Restaurant Digital Platform

This guide defines end-to-end checks for the implementation. It is not a substitute for the [REST contract](./contracts/openapi.yaml), [WebSocket contract](./contracts/websocket-events.md), or [data model](./data-model.md).

## Prerequisites

- Docker Engine and Docker Compose
- Flutter stable channel (web, Android, iOS, Linux, macOS, and Windows platforms already configured in the project)
- Chrome or Chromium for browser testing (optional; web-server target works in headless environments)
- Android emulator or device for mobile validation; iOS simulator/device and macOS host for iOS builds
- Python 3.x and the project's selected environment/package manager
- A configured payment provider sandbox, email/SMS test sink, and map/location test fixture; no production credentials are needed for local validation

## Start the Local Stack

From the repository root, start the API, PostgreSQL, Redis, and client dependencies using the checked-in Compose configuration:

```sh
docker compose -f deploy/docker/compose.yaml up --build
```

For a new acceptance-test database, apply migrations and seed the fixture once from a second
terminal. The fixture creates one restaurant and two food trucks with location-specific menu and
inventory data. Do not rerun the seed command against an already seeded database.

```sh
docker compose -f deploy/docker/compose.yaml run --rm api \
  alembic -c migrations/alembic.ini upgrade head
docker compose -f deploy/docker/compose.yaml run --rm api \
  python -m app.seed_data
```

The seed also creates a local-only manager account with access to all three locations. Generate
an eight-hour token for the manager entry screen with the same Compose environment:

```sh
docker compose --env-file deploy/docker/.env.example -f deploy/docker/compose.yaml run --rm api \
  python -m app.dev_token
```

Copy the printed token into the Manager workspace, then use `downtown-restaurant`, `main-truck`,
or `riverfront-truck` as the location identifier. The token command refuses to run when
`APP_ENV=production`; the example secret is strictly for local acceptance testing.

For a food-truck pickup test, open **Truck position** in the Manager workspace for that truck.
Confirm its fixture coordinates and set its service availability to **Open**. A truck's last
position expires after 15 minutes. The customer location picker has a **Refresh locations**
button to reload the status after a manager saves a position. The existing database can be reused.

For the optional Customer account acceptance screens, provision the idempotent local customer and
generate its separate eight-hour token:

```sh
docker compose --env-file deploy/docker/.env.example -f deploy/docker/compose.yaml run --rm api \
  python -m app.acceptance_customer
docker compose --env-file deploy/docker/.env.example -f deploy/docker/compose.yaml run --rm api \
  python -m app.dev_token --identity customer
```

In a second terminal, run the backend suite and Flutter client tests:

```sh
cd backend && pytest tests
cd client/flutter && flutter test
```

Run the Flutter web client in a browser using the API base URL configured for the local stack:

```sh
cd client/flutter
flutter devices                    # List available targets
flutter run -d chrome              # Run in Chrome (if installed and available)
# or
flutter run -d web-server          # Run as web server (portable across environments)
```

When using web-server, the app will be served at a dynamically assigned port (check the console output for the actual URL, typically `http://localhost:8080` or higher).

Run the Flutter mobile client on a connected device or emulator:

```sh
cd client/flutter && flutter devices
cd client/flutter && flutter run -d <device-id>
```

Alternatively, run the native desktop client (Linux, macOS, Windows):

```sh
cd client/flutter && flutter run -d linux    # Linux GTK desktop
cd client/flutter && flutter run -d macos    # macOS (requires macOS host)
cd client/flutter && flutter run -d windows  # Windows (requires Windows host)
```

For a release readiness check, build the Android target on a configured Android toolchain and the iOS target on macOS:

```sh
cd client/flutter && flutter build apk
cd client/flutter && flutter build ios --no-codesign
```

Expected baseline: API health check succeeds, database migrations complete, tests pass, and the web and mobile clients can load the location list and location-specific menu.

## End-to-End Scenarios

1. **Pickup order and tracking**: Select an open restaurant or truck; add an available item and valid options; submit with the payment sandbox. Verify the displayed total, fulfillment location, estimate, accepted status, and visible order tracker. Select email or text updates and confirm the destination using the link delivered after payment. Advance the order as authorized staff and verify the customer sees the tracker change within one minute and receives the update on each confirmed channel.
2. **Cross-platform customer flow**: Complete the same browse, customization, checkout, and order-tracking flow in a browser and on an iOS/Android mobile build. Verify behavior and order state remain consistent across clients.
3. **Retry safety and payment failure**: Submit the same checkout twice using the same idempotency key. Verify one order/payment attempt is created. Simulate a declined or delayed provider result; verify the order is not shown as paid/accepted and the customer receives a recoverable outcome.
4. **Truck status**: Update a truck's service status and coordinates as authorized staff. Verify the customer sees the update; advance the test clock beyond 15 minutes without another location report and verify the location is labeled stale and not presented as confirmed for a new order.
5. **Delivery availability**: Configure an in-area and out-of-area address. Verify the service-area response and that an unavailable delivery option is rejected before payment with pickup alternatives where available.
6. **Dine-in assistance and payment**: Activate a table, submit a table-linked order, then create a service request. Verify authorized staff see the correct table and that an unclaimed request remains open until handled. Review and settle the open bill with and without an optional tip; verify the resulting total and settled state.
7. **Role and location access**: Sign in as staff assigned to one location and attempt a manager-only action and an operation at an unassigned location. Verify both are denied without exposing restricted records.
8. **Staff-entered orders**: Record a phone or in-person order at a location and verify it appears in that location's queue with the correct fulfillment mode and status workflow.
9. **Inventory and menu availability**: Lower an ingredient below its threshold at one location. Verify a manager alert and item availability change at that location only.
10. **Preferences, history, and rewards**: Set a dietary preference and verify the menu shows preference matches separately from allergen guarantees. Complete an eligible order, verify it appears in account history, apply an eligible reward to a later order, and verify its effect in the pre-payment total.

For measurable acceptance, repeat the matching scenarios in the feature spec and record the timed completion, status propagation, and staff request visibility results against the stated thresholds.

## Test optional email and text updates

Run the database migrations, then configure the worker with the following values using the
same Compose environment as the API.

- `MESSAGING_WEBHOOK_URL` is the gateway's POST endpoint. Use an email/SMS test sink for local checks.
- `MESSAGING_PUBLIC_API_BASE_URL` is the customer's reachable API base including `/api/v1`.
  For Chrome on the default local stack, use `http://localhost:8000/api/v1`.
- `MESSAGING_API_KEY` is the gateway's bearer credential, when required. Keep it in the local
  environment or deployed secret store.

The worker posts JSON with `channel` (`email` or `text`), `destination`, `subject`, and `body`.
The gateway must durably deduplicate `Idempotency-Key` and return a successful 2xx on replay
of a message it already accepted. It can return a provider reference in `X-Message-Id`.
Timeouts, HTTP 408 and 429, and server errors are retried with the same key. Deployed URLs use
HTTPS. With the gateway unconfigured, messages remain queued and the tracker is available.

In checkout, choose a channel and enter a test destination, then complete the sandbox payment.
Open the confirmation link received on that channel within 24 hours and click **Confirm**.
Check that the current order status arrives, then advance it in the Staff workspace and check
the next message. With both channels selected, confirm each destination independently.

## Record Measured Outcomes (SC-001–SC-007)

For a local pickup rehearsal, start the development Compose stack with
`--env-file deploy/docker/.env.example` to enable `LOCAL_TEST_CHECKOUT`. Create a new
pickup order and choose **Complete test payment**, then wait for **Payment confirmed**.
This exercises the simulated payment and order acceptance flow without a card or
provider account. The SC-001 run below uses a configured payment-provider sandbox.

### Stripe sandbox pickup checkout on Chrome

1. Create or open a [Stripe sandbox](https://dashboard.stripe.com/sandboxes). Install the
   [Stripe CLI](https://docs.stripe.com/cli/install) and sign in with `stripe login`.
2. Run the listener below and leave it open. Use the webhook signing secret printed by this
   listener and the secret API key from the same sandbox.

   ```sh
   stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired --forward-to http://127.0.0.1:8000/api/v1/webhooks/payments/stripe
   ```

3. From the repo root, copy `deploy/docker/.env.example` to `deploy/docker/.env` if it
   does not exist. Edit the ignored `.env` locally. Set
   `STRIPE_SANDBOX_SECRET_KEY` to the sandbox key starting with `sk_test_`,
   `STRIPE_WEBHOOK_SECRET` to the listener secret starting with `whsec_`, and
   `LOCAL_TEST_CHECKOUT=false`. Restart the existing acceptance API.

   ```sh
   docker compose -p drs-t064-review --env-file deploy/docker/.env -f deploy/docker/compose.yaml up -d --build api
   ```

4. In Flutter, start a **new** guest pickup order, select **Open secure payment**, and use
   a [Stripe test card](https://docs.stripe.com/testing#cards), such as
   `4242 4242 4242 4242` with a future expiry and any three-digit CVC. After Stripe
   finishes, return to the Flutter tab and click **I completed payment — check status**.
   The test is confirmed when Flutter displays **Payment confirmed** and the Stripe
   listener shows HTTP 204 for `checkout.session.completed`.

Use [sc-results.md](./sc-results.md) to capture the measurements required by the feature spec.

Suggested approach:

- Use a stopwatch (or screen recording) for SC-001.
- Use the customer and staff UIs plus the REST/WebSocket logs for SC-002–SC-004.
- For SC-005, record the estimate shown to the customer and the actual ready time / updated estimate events.
- For SC-006, verify location-specific inventory and menu availability from the manager view.
- For SC-007, verify preference match vs allergen disclosure messaging in the customer account + menu UI.
