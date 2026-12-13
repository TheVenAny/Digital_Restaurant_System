# Digital Restaurant System

A web and mobile application that connects customer ordering, kitchen fulfillment, and location management for Downtown Restaurant, Main Street Food Truck, and Riverfront Food Truck. Each location has its own menu availability, inventory, and order queue.

## What you can do

| Workspace | Features |
| --- | --- |
| Customer | Browse menus and place pickup or delivery orders as a guest. Track order status and estimated fulfillment time. At Downtown Restaurant, use a table code to order, request assistance, or review the bill. Optional accounts support dietary preferences, order history, and rewards. |
| Staff | Manage orders at an assigned location, update status and estimates, and respond to service requests from assigned tables. |
| Manager | Update location hours, service modes, truck positions, menu prices, and availability. Review inventory and low-stock alerts by location. |

## Run locally in Chrome

You need Git, Docker with Compose v2, Flutter with Dart 3.8 or later, and Chrome. Start Docker and run `flutter doctor` to check your web toolchain. The default setup uses simulated pickup payments and can run without payment-provider credentials.

### 1. Clone the repository and start the database

Run these commands in a terminal and keep it open for the remaining backend commands.

```sh
git clone https://github.com/TheVenAny/Digital_Restaurant_System.git
cd Digital_Restaurant_System

DRS_PROJECT=${DRS_PROJECT:-docker}

drs() {
  docker compose -p "$DRS_PROJECT" --env-file deploy/docker/.env.example \
    -f deploy/docker/compose.yaml "$@"
}

drs up -d --wait postgres redis
drs build api worker
drs run --rm --no-deps api alembic -c migrations/alembic.ini upgrade head
```

### 2. Load demo data and start the API

Run the seed command once on a new local database. It adds the restaurant, both food trucks, their menus and stock, and a demo Manager account. Skip it if you already seeded this database.

```sh
drs run --rm --no-deps api python -m app.seed_data
```

```sh
drs up -d api worker
curl --fail --silent --show-error --retry 10 --retry-connrefused \
  http://127.0.0.1:8000/api/v1/ready
```

The readiness response should report that PostgreSQL and Redis are healthy. The interactive API reference is available at [localhost:8000/docs](http://localhost:8000/docs).

### 3. Start the web app

In a second terminal, start from the repository root.

```sh
cd client/flutter
flutter pub get
flutter run -d web-server --web-port=8080 \
  --dart-define=API_BASE_URL=http://localhost:8000/api/v1
```

Open [localhost:8080](http://localhost:8080) in Chrome. The [local quickstart](specs/001-restaurant-digital-platform/quickstart.md) covers alternative ports, Android, iPhone, and tablet setup. To stop the demo, press `q` in the Flutter terminal and run `drs stop` in the backend terminal. The database is retained.

## Evaluate the application

1. **Place a pickup order.** Choose **Customer → Open → Downtown Restaurant** and add an available item. Select pickup, place the order, choose **Complete test payment**, and open **Track order**. Look for **Accepted**, the pickup location, and the estimated fulfillment time.
2. **Check a live staff update.** Follow the [Staff setup](specs/001-restaurant-digital-platform/quickstart.md#staff-and-the-demo-table) to generate a local token. In a second browser tab, sign in as Staff at `downtown-restaurant`. In **Order queue and kitchen updates**, find the order, change it to **Preparing**, and save. The customer tracker should reflect the change while the original tab stays open.
3. **Inspect location-specific inventory.** Run `drs exec api python -m app.dev_token --identity manager` in the backend terminal. Paste the token into **Manager → Open** with an assigned location ID. Open **Inventory and low-stock alerts**. Sign out and repeat with another location ID to compare stock.
4. **Try dine-in service.** Use the [dine-in demo instructions](specs/001-restaurant-digital-platform/quickstart.md#run-a-pickup-and-dine-in-demo) to enable dine-in at Downtown Restaurant and open table `QS-A1`. Request assistance as a customer and check **Table service requests** as the assigned Staff member.

The demo location IDs are `downtown-restaurant`, `main-truck`, and `riverfront-truck`. Generate sign-in tokens from the backend you are evaluating. The [workspace sign-in guide](specs/001-restaurant-digital-platform/quickstart.md#sign-in-to-the-workspaces) also covers the optional Customer account.

### Known limitations

- Delivery checkout requires the delivery address and its latitude and longitude.
- Truck ordering becomes unavailable after 15 minutes without a confirmed position. A Manager can refresh the position through **Food-truck position**.
- Dine-in supports bill review, and its payment link is a placeholder. Use pickup for the [Stripe sandbox checkout demo](specs/001-restaurant-digital-platform/quickstart.md#stripe-sandbox-pickup-checkout-on-chrome).

### Tests and results

From `client/flutter`, run `flutter analyze` and `flutter test`. The [test guide](specs/001-restaurant-digital-platform/quickstart.md#run-the-tests-and-stop-the-stack) includes the command for running the backend pytest suite in a disposable container.

In the recorded Stripe sandbox trials, five of five pickup checkouts completed within three minutes without staff assistance. Five of five order-status updates reached the customer tracker within one minute. See the [acceptance results](specs/001-restaurant-digital-platform/sc-results.md) for trial details, platform coverage, and the remaining evaluation criteria.

## Architecture and source layout

The Flutter client uses a Python FastAPI backend, with WebSockets for live updates. PostgreSQL stores application records, Redis distributes live events, and a worker handles scheduled and background work. Docker Compose runs the backend services locally.

| Path | Contents |
| --- | --- |
| [client/flutter](client/flutter/) | Flutter app and client tests |
| [backend](backend/) | FastAPI app, worker, database migrations, and backend tests |
| [deploy/docker](deploy/docker/) | Local Compose configuration, Dockerfiles, and example settings |
| [specs/001-restaurant-digital-platform](specs/001-restaurant-digital-platform/) | Requirements, design, API contracts, tasks, and acceptance evidence |

## Documentation

- [Local quickstart](specs/001-restaurant-digital-platform/quickstart.md)
- [Feature specification](specs/001-restaurant-digital-platform/spec.md)
- [Data model](specs/001-restaurant-digital-platform/data-model.md)
- [REST API contract](specs/001-restaurant-digital-platform/contracts/openapi.yaml)
- [WebSocket contract](specs/001-restaurant-digital-platform/contracts/websocket-events.md)
- [AWS production deployment](deploy/aws/README.md)
- [License](LICENSE)

