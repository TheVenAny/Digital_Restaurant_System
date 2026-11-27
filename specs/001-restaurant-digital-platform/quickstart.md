# Restaurant Digital Platform quickstart

This guide runs the local API, worker, PostgreSQL, Redis, and Flutter app. For deployment
and interface details, see the [AWS guide](../../deploy/aws/README.md),
[REST contract](./contracts/openapi.yaml), [WebSocket contract](./contracts/websocket-events.md),
and [data model](./data-model.md).

## Prerequisites

- Start Docker Desktop or another Docker Engine with Compose v2.
- Install Flutter and run `flutter doctor`. Use Chrome for web, an Android emulator for Android,
  or Xcode and an iOS simulator on macOS for iPhone or iPad.
- The local pickup demo uses simulated payment. Use the [Stripe sandbox](#stripe-sandbox-pickup-checkout-on-chrome)
  and an [email/SMS test sink](#test-optional-email-and-text-updates) for provider-specific checks.

## Start the local stack

Run these commands in the repository root, the directory containing `deploy/` and `client/`.
Keep this terminal for backend commands. Define `drs` again when you open a new backend terminal.
Use `docker compose ls` to find the existing project name and set `DRS_PROJECT` if it differs from `docker`.

```sh
DRS_PROJECT=${DRS_PROJECT:-docker}
DRS_ENV_FILE=${DRS_ENV_FILE:-deploy/docker/.env.example}

drs() {
  docker compose -p "$DRS_PROJECT" --env-file "$DRS_ENV_FILE" -f deploy/docker/compose.yaml "$@"
}

drs up -d --wait postgres redis
drs build api worker
drs run --rm --no-deps api alembic -c migrations/alembic.ini upgrade head
```

On a **new, empty local database**, load the fixtures once. Existing seeded databases can skip this command.

```sh
drs run --rm --no-deps api python -m app.seed_data
```

Start the API and worker, then check readiness and the location list.

```sh
drs up -d api worker
drs ps
curl --fail --silent --show-error --retry 10 --retry-connrefused \
  "http://127.0.0.1:${API_PORT:-8000}/api/v1/ready"
curl --fail --silent --show-error "http://127.0.0.1:${API_PORT:-8000}/api/v1/locations"
```

Readiness should show PostgreSQL and Redis healthy. The fixture includes Downtown Restaurant,
Main Street Food Truck, and Riverfront Food Truck. Open the API docs at
[localhost:8000/docs](http://localhost:8000/docs) when using the default port.

If you need an independent demo database alongside an older checkout, set the following in
the backend terminal before running the startup commands. Keep this same project and ports for
migration, seed, sign-in, and stop commands. Set `API_PORT=18080` in the Flutter terminal too.

```sh
DRS_PROJECT=restaurant-demo
export API_PORT=18080 POSTGRES_PORT=15433 REDIS_PORT=16380
```

After a normal stop, restart with `drs up -d`. After pulling changes that affect the API or
worker, repeat the build and migration steps before starting those services again.

## Run the Flutter app

Open a second terminal at the repo root and install the Flutter dependencies.

```sh
cd client/flutter
flutter pub get
flutter devices
```

### Chrome or web server

Run either command. With the web server, open the address Flutter prints in your browser.

```sh
flutter run -d chrome --dart-define="API_BASE_URL=http://localhost:${API_PORT:-8000}/api/v1"
```

```sh
flutter run -d web-server --web-port=8080 \
  --dart-define="API_BASE_URL=http://localhost:${API_PORT:-8000}/api/v1"
```

### Android emulator

Start a phone or tablet in Android Studio Device Manager. Run `flutter devices` and replace
`emulator-5554` if your device has a different ID. Android uses `10.0.2.2` to reach the Mac
or PC running Docker.

```sh
ANDROID_DEVICE=emulator-5554
flutter run -d "$ANDROID_DEVICE" \
  --dart-define="API_BASE_URL=http://10.0.2.2:${API_PORT:-8000}/api/v1"
```

For a USB-connected Android phone with debugging enabled, use the ID shown by `flutter devices`.
Run `adb -s "$ANDROID_DEVICE" reverse "tcp:${API_PORT:-8000}" "tcp:${API_PORT:-8000}"` and
use `127.0.0.1` in the API URL instead of `10.0.2.2`.

### iPhone or iPad simulator

On a Mac, boot an iPhone or iPad through Xcode's device tools and run `flutter devices`.
Replace `paste-device-id-here` with the simulator ID from that output.

```sh
IOS_DEVICE='paste-device-id-here'
flutter run -d "$IOS_DEVICE" \
  --dart-define="API_BASE_URL=http://127.0.0.1:${API_PORT:-8000}/api/v1"
```

A physical iPhone or iPad needs Xcode signing and an API URL reachable from that device.
Use the HTTPS URL for your test deployment as `API_BASE_URL`. The default Docker API binding
is local to the computer running Docker.

### Tablet and desktop

A tablet uses the same app. Choose an Android tablet emulator or an iPad simulator and use
the corresponding command above. For a tablet check, run the dine-in and Staff service
workflow below in portrait and landscape, and open Manager inventory for one location.

For a supported native desktop target, choose `macos`, `linux`, or `windows` from
`flutter devices` and pass the local API URL.

### Restart the Flutter app

Enter `q` in the terminal running Flutter to stop that client. Run the same launch command to
open it again. Changing `API_BASE_URL` requires a new `flutter run`.

## Sign in to the workspaces

The home screen offers **Customer**, **Staff**, and **Manager**. Manager provides the admin tools.
Staff and Manager each ask for an **Assigned location ID** and an **Access token**. Use the exact
location ID, such as `downtown-restaurant`. Generate local tokens against the API container you are
testing so the JWT settings match.

### Customer

Choose **Customer → Open** to browse and order as a guest. For the optional account demo,
run these commands in the backend terminal and paste the token into **Optional account sign in**.

```sh
drs exec api python -m app.acceptance_customer
drs exec api python -m app.dev_token --identity customer
```

### Manager (admin)

The seed gives the local `acceptance-manager` account access to `downtown-restaurant`,
`main-truck`, and `riverfront-truck`. Generate its eight-hour token in the backend terminal.

```sh
drs exec api python -m app.dev_token --identity manager
```

Choose **Manager → Open**, paste the token, enter a location ID, and select **Continue**.
Try **Menu and pricing** or **Inventory and low-stock alerts**. Sign out and use a different
location ID to check another site.

For an older seeded database without `acceptance-manager`, use an existing manager identity
with a location grant, or start the separate demo database described above and seed it once.

### Staff and the demo table

Run this block in the backend terminal. It creates or reuses a local staff account assigned to
`downtown-restaurant`, opens the demo table `QS-A1`, and prints a one-hour Staff token.
Run it again when the token expires or if the demo table session was closed. The token helper
accepts development and test environments.

```sh
drs exec -T api python - <<'PY'
from datetime import timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.dev_token import _create_acceptance_token
from app.domain.dining import DiningTable, DiningTableSession, TableAssignment
from app.domain.locations import Location
from app.domain.staff import Role, StaffAccount, StaffLocation

staff_id = "quickstart-staff"
location_id = "downtown-restaurant"
table_id = "QS-A1"
token = _create_acceptance_token(
    subject=staff_id,
    claims={"role": "staff", "locationIds": [location_id]},
    lifetime=timedelta(hours=1),
)

with SessionLocal.begin() as db:
    if db.get(Location, location_id) is None:
        raise SystemExit("Load the local seed fixtures first.")

    role = db.scalar(select(Role).where(Role.name == "staff"))
    if role is None:
        role = Role(id="role-quickstart-staff", name="staff")
        db.add(role)
    staff = db.get(StaffAccount, staff_id)
    if staff is None:
        staff = StaffAccount(id=staff_id, login_identifier="quickstart-staff@local.test")
        db.add(staff)
    staff.status = "active"
    db.flush()

    grant = db.scalar(select(StaffLocation).where(
        StaffLocation.staff_account_id == staff_id,
        StaffLocation.location_id == location_id,
    ))
    if grant is None:
        db.add(StaffLocation(staff_account_id=staff_id, location_id=location_id, role_id=role.id))
    else:
        grant.role_id = role.id
        grant.revoked_at = None

    table = db.get(DiningTable, table_id)
    if table is None:
        table = DiningTable(id=table_id, location_id=location_id, table_label="Quickstart A1")
        db.add(table)
    if table.location_id != location_id:
        raise SystemExit("The demo table ID already belongs to a different location.")
    table.active = True
    if table.current_session is None:
        table.sessions.append(DiningTableSession(table_id=table_id))
    if not any(assignment.staff_member_id == staff_id and assignment.is_active()
               for assignment in table.assignments):
        table.assignments.append(TableAssignment(table_id=table_id, staff_member_id=staff_id))

print(token)
PY
```

Choose **Staff → Open**, enter `downtown-restaurant`, paste the printed token, and select
**Continue**. The token and active grant both belong to that location. Use **Order queue and
kitchen updates** for pickup orders or **Table service requests** for `QS-A1`. If sign-in or
API access fails, verify the selected workspace, exact location ID, token expiry, and the
Compose project used to issue the token.

## Run a pickup and dine-in demo

1. In **Customer**, choose Downtown Restaurant, customize an available item, add it to the cart,
   and place a pickup order. Choose **Complete test payment**, then **Track order**. Check that
   the tracker shows **Accepted**, the pickup location, an estimate, and **Live updates connected**.
2. Keep the customer tracker open. In another web tab or device connected to the same backend,
   sign in as Staff at `downtown-restaurant` and open **Order queue and kitchen updates**.
   Open the matching order, select **Preparing**, and tap **Save status update**. Verify the
   tracker changes, then repeat for **Ready for pickup**.
3. In Manager, sign in for `downtown-restaurant`, open **Location operations**, select **Dine in**
   under service modes, and choose **Save location operations**. Then in Customer, select
   Downtown Restaurant, tap **Dine in**, enter `QS-A1`, and tap **Continue**.
   Add an item and select **Send order to kitchen** from the order review. Tap **Request assistance**
   and **Notify staff**. In Staff, open **Table service requests**, find `QS-A1`, then use
   **Claim request** and **Mark handled**.
   Return to Customer and open **View bill** to check the itemized total and optional tip.
4. To test truck ordering, sign in to Manager for `main-truck` or `riverfront-truck`. Open
   **Food-truck position**, confirm the saved coordinates, choose **Open**, and select **Update truck position**.
   Return to Customer and tap **Refresh locations**. The system pauses new orders at that truck
   after 15 minutes without a position confirmation.

The dine-in demo reaches bill review. The current dine-in checkout returns a placeholder payment
URL. Use the pickup flow for a complete payment demonstration.

## Run the tests and stop the stack

In the backend terminal, run the Python suite in a disposable API container.

```sh
drs run --rm --no-deps -e LOCAL_TEST_CHECKOUT=false api sh -c '
  python -m venv --system-site-packages /tmp/drs-tests &&
  /tmp/drs-tests/bin/python -m pip install "pytest>=8.3,<9" "pytest-asyncio>=0.23.8,<1" "httpx>=0.27,<1" &&
  /tmp/drs-tests/bin/python -m pytest -q -p no:cacheprovider tests
'
```

From `client/flutter`, run the Flutter tests.

```sh
flutter analyze
flutter test
```

Use `drs logs --tail=100 api worker` when a request fails. Compare the Flutter API URL with the
host and port used in the readiness check. Stop each Flutter client with `q`, then run
`drs stop` to stop the backend and retain the database.

## End-to-End Scenarios

1. **Pickup order and tracking**: Select an open restaurant or truck; add an available item and valid options; submit with the payment sandbox. Verify the displayed total, fulfillment location, estimate, accepted status, and visible order tracker. Select email or text updates and confirm the destination using the link delivered after payment. Advance the order as authorized staff and verify the customer sees the tracker change within one minute and receives the update on each confirmed channel.
2. **Cross-platform customer flow**: Complete the same browse, customization, checkout, and order-tracking flow in a browser and on an iOS/Android mobile build. Verify behavior and order state remain consistent across clients.
3. **Retry safety and payment failure**: Submit the same checkout twice using the same idempotency key. Verify one order/payment attempt is created. Simulate a declined or delayed provider result; verify the order is not shown as paid/accepted and the customer receives a recoverable outcome.
4. **Truck status**: Update a truck's service status and coordinates as authorized staff. Verify the customer sees the update; advance the test clock beyond 15 minutes without another location report and verify the location is labeled stale and not presented as confirmed for a new order.
5. **Delivery availability**: Configure an in-area and out-of-area address. Verify the service-area response and that an unavailable delivery option is rejected before payment with pickup alternatives where available.
6. **Dine-in assistance and bill review**: Activate a table, submit a table-linked order, then create a service request. Verify authorized staff see the correct table and that an unclaimed request remains open until handled. Review the open bill with and without an optional tip and verify the displayed total.
7. **Role and location access**: Sign in as staff assigned to one location and attempt a manager-only action and an operation at an unassigned location. Verify both are denied without exposing restricted records.
8. **Staff-entered orders**: Record a phone or in-person order at a location and verify it appears in that location's queue with the correct fulfillment mode and status workflow.
9. **Inventory and menu availability**: Lower an ingredient below its threshold at one location. Verify a manager alert and item availability change at that location only.
10. **Preferences, history, and rewards**: Set a dietary preference and verify the menu shows preference matches separately from allergen guarantees. Complete an eligible order, verify it appears in account history, apply an eligible reward to a later order, and verify its effect in the pre-payment total.

For measurable acceptance, repeat the matching scenarios in the feature spec and record the timed completion, status propagation, and staff request visibility results against the stated thresholds.

## Test optional email and text updates

Run the database migrations, then set the following values in your local
`deploy/docker/.env`. If the file is missing, copy `deploy/docker/.env.example` first.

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

Use the same Compose project and recreate its worker after changing the settings.

```sh
DRS_ENV_FILE=deploy/docker/.env
drs up -d --force-recreate worker
```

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
   stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired \
     --forward-to "http://127.0.0.1:${API_PORT:-8000}/api/v1/webhooks/payments/stripe"
   ```

3. From the repo root, copy `deploy/docker/.env.example` to `deploy/docker/.env` if it
   does not exist. Edit the ignored `.env` locally. Set
   `STRIPE_SANDBOX_SECRET_KEY` to the sandbox key starting with `sk_test_`,
   `STRIPE_WEBHOOK_SECRET` to the listener secret starting with `whsec_`, and
   `LOCAL_TEST_CHECKOUT=false`. Restart the existing acceptance API.

   ```sh
   DRS_ENV_FILE=deploy/docker/.env
   drs up -d --build api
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
