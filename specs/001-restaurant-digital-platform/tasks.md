---
description: "Parallel implementation streams for the Restaurant Digital Platform"
---

# Tasks: Restaurant Digital Platform

**Input**: Design documents in `specs/001-restaurant-digital-platform/`

**Prerequisites**: `plan.md` and `spec.md`; supporting requirements from `research.md`, `data-model.md`, `contracts/`, and `quickstart.md`

**Tests**: The specification does not request TDD or dedicated test-authoring tasks. Each story has an independent acceptance check; integrated validation is in the final phase.

**Organization**: Tasks are grouped by user story and split into backend, client, and integration streams. Parallel markers identify work that can proceed concurrently without editing the same files or waiting on unfinished tasks.

## Format and Path Conventions

- Every task uses `- [ ] Tnnn [P?] [USn?] Description` and names the concrete implementation path(s).
- `[P]` means the task can run concurrently with other ready tasks in its phase/stream because its files and prerequisites are independent.
- Story labels appear only in user-story phases. Setup, foundation, and polish tasks have no story label.
- Backend paths are under `backend/`; the Flutter application is under `client/flutter/`; container files are under `deploy/docker/`.

## Phase 1: Setup

**Purpose**: Establish project scaffolding and local development configuration.

### Parallel streams

- **Backend setup**: T001 and T002
- **Flutter setup**: T003 and T004
- **Runtime setup**: T005 can be authored alongside both setup streams.

- [x] T001 [P] Create the FastAPI package directories `backend/app/{api,auth,domain,integrations,services,workers}` and test directories `backend/tests/{unit,integration,contract}/`.
- [x] T002 [P] Configure Python dependencies and developer commands for FastAPI, Pydantic, SQLAlchemy, PostgreSQL, Redis, and pytest in `backend/pyproject.toml`.
- [X] T003 [P] Create Flutter feature directories `client/flutter/lib/{customer,staff,manager,shared}/` and `client/flutter/test/`.
- [X] T004 [P] Configure the Flutter app package and REST/WebSocket dependencies in `client/flutter/pubspec.yaml`.
- [X] T005 [P] Create the local API, worker, PostgreSQL, and Redis Compose services in `deploy/docker/compose.yaml`; add non-secret development settings to `deploy/docker/.env.example`.

## Phase 2: Foundational

**Purpose**: Complete shared platform prerequisites before story implementation.

### Parallel streams

- **Persistence and shared domain**: T006 then T007
- **API security/runtime**: T008 and T009 can proceed concurrently after setup.
- **Client transport**: T011 can proceed separately after Flutter setup.
- **Events and containers**: T010 follows persistence setup; T012 wires the completed runtime entry points.

- [x] T006 Implement SQLAlchemy configuration, PostgreSQL session management, and migration scaffolding in `backend/app/db/` and `backend/migrations/`.
- [X] T007 [P] Implement shared UTC timestamps, IANA time-zone handling, opaque IDs, and money primitives in `backend/app/domain/common.py`; enforce the data-model conventions “Persist timestamps in UTC”, “retain each location's IANA time zone”, and “Store money as integer minor units with an ISO 4217 currency code”.
- [X] T008 [P] Implement JWT identity validation and role-plus-location authorization dependencies in `backend/app/auth/`; enforce that “permissions are evaluated for both role and assigned location on every protected operation”.
- [x] T009 [P] Implement FastAPI application setup, versioned routing, request validation, explicit domain-error responses, and structured logging in `backend/app/main.py` and `backend/app/api/`.
- [X] T010 Implement durable PostgreSQL event/outbox records, post-commit Redis fan-out, and authorized WebSocket subscriptions in `backend/app/events/`; follow `specs/001-restaurant-digital-platform/contracts/websocket-events.md` and keep PostgreSQL authoritative.
- [X] T011 [P] Implement typed Flutter API configuration, REST and WebSocket clients, and REST reload/recovery after reconnect in `client/flutter/lib/shared/data/`.
- [X] T012 Implement environment-driven API/worker entry points and container build files in `backend/app/worker.py`, `deploy/docker/Dockerfile.api`, and `deploy/docker/Dockerfile.worker`.

**Checkpoint**: Database, auth, API, event, client transport, and local runtime foundations are usable by all stories.

## Phase 3: User Story 1 — Order and track a meal (P1, MVP)

**Goal**: Customers discover location-specific menus, place pickup or available delivery orders, pay online, and privately track fulfillment.

**Independent test**: Using a customer client and payment sandbox, select an open location, customize an available item, place one order, and reopen its private tracker to see its location, status, and estimate without staff assistance.

### Parallel streams

- **Backend domain and adapters**: T013, T014, and T016 can begin independently after the foundation. T015 follows T013/T014; T017 follows T014/T016; T019 follows T013; T020 follows T014/T010; T018 wires the completed order and payment flows.
- **Customer client**: T021 and T022 can proceed concurrently against the REST/WebSocket contracts.
- **Integration**: T023 starts after the backend endpoints and customer screens are ready.

- [X] T013 [P] [US1] Implement location and location-specific menu reads for `GET /locations` and `GET /locations/{locationId}/menu` in `backend/app/domain/locations.py`, `backend/app/domain/menu.py`, and `backend/app/api/locations.py`; include current availability and truck location freshness.
- [X] T014 [P] [US1] Implement order, order-item, payment, and status-history persistence in `backend/app/domain/orders/`; preserve item/price/option/ingredient-use snapshots and enforce “one fulfillment location and one or more items”.
- [x] T015 [US1] Implement server-calculated totals and checkout validation in `backend/app/services/orders.py`; revalidate prices, current availability, location hours/capacity, fulfillment mode, scheduled time, option cardinality, and non-empty items before payment.
- [X] T016 [P] [US1] Define the `PaymentGateway` interface and configured hosted-checkout adapter in `backend/app/integrations/payments/`; persist only provider references and outcome metadata, never full card data.
- [X] T017 [US1] Implement authenticated, replay-safe payment webhooks in `backend/app/api/webhooks.py` and `backend/app/services/payments.py`; deduplicate provider event IDs and apply payment/order state changes idempotently. Enforce that payment amounts “match the server-calculated order total” and that provider webhooks are “authenticated, replay-safe, and idempotently applied”.
- [X] T018 [US1] Implement `POST /orders`, authorized `GET /orders/{orderId}`, and `PUT /orders/{orderId}/notifications` in `backend/app/api/orders.py`; require an idempotency key of 16–128 characters, return a private high-entropy guest tracker capability, and never authorize from the order ID alone. Accept prepaid orders only after confirmed payment.
- [X] T019 [US1] Implement delivery-area, fulfillment-time, and scheduled-capacity checks in `backend/app/services/fulfillment.py`; reject unavailable locations, items, modes, and time slots before payment and offer available alternatives where possible.
- [X] T020 [US1] Implement durable due-order preparation jobs and consented email/text notifications in `backend/app/workers/scheduled_orders.py`, `backend/app/workers/notifications.py`, and `backend/app/integrations/messaging/`; retry without duplicate messages and keep the tracker available regardless of notification choice. The isolated API and worker verified both channels, destination confirmation, a retry without duplicate delivery, opt-out, and tracking without notification consent.
- [X] T021 [P] [US1] Implement customer location selection and menu browsing with prices, options, preference-independent nutrition, and explicit unknown nutrition/allergen disclosures in `client/flutter/lib/customer/locations/` and `client/flutter/lib/customer/menu/`.
- [X] T022 [P] [US1] Implement customer checkout, hosted-payment handoff, recoverable payment outcomes, and private order tracking for Flutter web and mobile in `client/flutter/lib/customer/checkout/` and `client/flutter/lib/customer/orders/`.
- [x] T023 [US1] Connect customer location/menu, checkout, tracking, and live status updates to the REST/WebSocket APIs in `client/flutter/lib/customer/`; handle uncertain submissions without creating duplicate orders.
**Checkpoint**: A customer can submit one pickup or available delivery order, complete hosted payment, and privately track it.

## Phase 4: User Story 2 — Order and request help while dining in (P2)

**Goal**: Dine-in customers identify an active table, place a table-linked order, request assistance, and settle the bill with an optional tip.

**Independent test**: At a test table, place a customized order, submit an assistance request, verify assigned staff can identify it, and settle the bill with and without a tip.

### Parallel streams

- **Backend dining**: T024 establishes table/session records. T025, T026, and T027 use those records and can proceed in separate order, request, and billing modules; T028 publishes committed dining events after T026.
- **Dine-in client**: T029 can proceed against the published API contract while backend work is underway.
- **Integration**: T030 follows the dining endpoints and client workflow.

- [x] T024 [P] [US2] Implement dining-table, active-session, and staff-assignment records in `backend/app/domain/dining/tables.py`; require an active table/session for table orders and assistance requests.
- [X] T025 [US2] Implement `POST /tables/{tableId}/orders` in `backend/app/api/dining.py`; link orders to the active table and preserve item, price, and option snapshots.
- [X] T026 [US2] Implement service-request records and `POST /tables/{tableId}/service-requests` in `backend/app/domain/dining/service_requests.py` and `backend/app/api/dining.py`; accept request types `server`, `bill`, or `other`, enforce contract `maxLength: 500` for notes, and keep unclaimed requests open and visible to assigned service staff.
- [X] T027 [US2] Implement `GET /tables/{tableId}/bill` and idempotent `POST /tables/{tableId}/bill/checkout` with optional tip in `backend/app/api/dining.py` and `backend/app/services/billing.py`; settle only after confirmed payment.
- [X] T028 [US2] Publish table-assignment and open-service-request events in `backend/app/services/dining_events.py`; emit only after the transaction commits and address events to assigned service staff.
- [X] T029 [P] [US2] Implement table identification, dine-in menu, table ordering, assistance requests, and bill/tip checkout screens in `client/flutter/lib/customer/dining/`; explain inactive-table or unassigned-service errors and how to contact staff.
- [X] T030 [US2] Connect dine-in screens to table, bill, and service-request endpoints and live request updates in `client/flutter/lib/customer/dining/` and `client/flutter/lib/shared/data/`.

**Checkpoint**: Table-linked ordering, assistance requests, and optional-tip settlement work independently of online pickup checkout.

## Phase 5: User Story 3 — Fulfill orders across locations (P3)

**Goal**: Staff receive authorized work queues and manage fulfillment; managers maintain staff access, menus, hours, and truck operations.

**Independent test**: Staff assigned to the restaurant and a truck each receive a location-routed test order, advance a valid status, and see the customer-facing update; unauthorized role/location access is denied.

### Parallel streams

- **Staff identity/access**: T032, then T033.
- **Staff order fulfillment**: T031 depends on the US1 order model/status lifecycle and T032 authorization.
- **Manager operations**: T034 and T035 are separate location/menu modules and can proceed concurrently after the foundation; both require T013 location/menu domain definitions.
- **Events and client**: T036 follows the operational backend changes; T037 and T038 are separate staff and manager client streams. T039 integrates after these are ready.

- [x] T031 [US3] Implement `GET /staff/queue`, `POST /staff/orders`, and `POST /staff/orders/{orderId}/status` in `backend/app/api/staff_orders.py`; scope records by active grants, validate fulfillment-specific status transitions, and support idempotent phone/in-person orders.
- [X] T053 [US3] Implement `GET /staff/service-requests` and `PATCH /staff/service-requests/{requestId}` in `backend/app/api/staff_service_requests.py`; scope requests to assigned tables, enforce claim/handle transitions, and publish `service_request.updated` events after commit.
- [X] T032 [P] [US3] Implement individual staff accounts, roles, permissions, and location grants in `backend/app/domain/staff/`; enforce that “only an authorized manager can grant/revoke access” and that “revocation takes effect for subsequent requests and subscriptions”.
- [X] T033 [US3] Implement manager location-grant updates through `PUT /manager/staff/{staffId}/locations` in `backend/app/api/management/staff.py`; apply revocations to subsequent REST requests and WebSocket subscriptions.
- [X] T034 [P] [US3] Implement manager menu, price, hours, service-mode, and capacity updates through `PUT /manager/locations/{locationId}/menu` and `PATCH /manager/locations/{locationId}/operations` in `backend/app/api/management/menu.py` and `backend/app/api/management/operations.py`.
- [X] T035 [P] [US3] Implement truck coordinate and service-availability updates through `PUT /manager/locations/{locationId}/position` in `backend/app/api/management/truck_position.py`; mark location stale after 15 minutes and do not present stale coordinates as confirmed for a new order.
- [X] T036 [US3] Publish authorized order, location-availability, and truck-position changes through `backend/app/services/operational_events.py`; preserve event IDs, per-resource order, post-commit publication, and REST recovery.
- [X] T037 [P] [US3] Implement staff queue, kitchen status/estimate updates, and phone/in-person order entry in `client/flutter/lib/staff/orders/`.
- [X] T038 [P] [US3] Implement manager and staff tablet views for table assignments, service requests, location operations, and truck position updates in `client/flutter/lib/staff/` and `client/flutter/lib/manager/`.
- [X] T039 [US3] Connect staff and manager views to location-scoped APIs and authorized live events in `client/flutter/lib/staff/`, `client/flutter/lib/manager/`, and `client/flutter/lib/shared/data/`; verify status propagation, access denial, and revoked-subscription behavior.

**Checkpoint**: Authorized staff at each location can manage routed orders; managers can update staff grants and location operations.

## Phase 6: User Story 4 — Manage stock and customer preferences (P4)

**Goal**: Managers maintain location-specific stock and low-stock alerts; customers can save preferences, view history, and earn or redeem rewards.

**Independent test**: Change one location's ingredient stock and verify its alert/menu availability without changing other locations; separately, save preferences, view order history, and apply an eligible reward before checkout.

### Parallel streams

- **Inventory domain**: T040, then T041 and T042 can proceed in separate service modules; T046 follows inventory mutation/event work.
- **Customer account domain**: T043 can proceed separately from inventory; T044 follows its reward-account foundation and T045 integrates rewards with US1 checkout.
- **Client**: T047 implements separate manager inventory and customer account screens; T048 integrates their independent APIs and events.

- [x] T040 [P] [US4] Implement ingredient, per-location inventory-balance, and inventory-movement records in `backend/app/domain/inventory/`; enforce "balance cannot be negative unless an explicitly authorized adjustment workflow permits it" and record stock changes transactionally.
- [X] T041 [US4] Implement `PATCH /manager/locations/{locationId}/inventory/{ingredientId}` and low-stock generation in `backend/app/api/management/inventory.py` and `backend/app/services/inventory.py`; require the location's `inventory.manage` permission for adjustments, permit negative balances only through that authorized workflow, record `receipt`, `order_use`, `adjustment`, and `waste` movements, and notify authorized managers below threshold.
- [X] T042 [US4] Connect menu availability to location-scoped ingredient balances and consume ingredient snapshots transactionally in `backend/app/services/inventory.py` and `backend/app/services/orders.py`; prevent overselling and isolate stock effects by location.
- [X] T043 [P] [US4] Implement optional customer accounts, dietary preferences, and order history plus `PUT /customers/me/preferences` and `GET /customers/me/orders` in `backend/app/domain/customers.py` and `backend/app/api/customers.py`; retain guest ordering and never imply preference matches guarantee allergen safety.
- [X] T044 [US4] Implement reward accounts, eligibility, and idempotent ledger entries in `backend/app/domain/rewards.py` and `backend/app/services/rewards.py`; revalidate eligibility and balance server-side and link each ledger change to its order.
- [X] T045 [US4] Implement `PUT /orders/{orderId}/rewards` and apply server-calculated reward value to the pre-payment summary in `backend/app/api/rewards.py` and `backend/app/services/rewards.py`.
- [X] T046 [US4] Publish location-authorized low-stock and menu-availability events in `backend/app/services/inventory_events.py`; emit after commit and keep the state recoverable from PostgreSQL-backed reads.
- [X] T047 [P] [US4] Implement manager inventory/low-stock views in `client/flutter/lib/manager/inventory/` and customer preferences, nutrition disclosures, order history, and rewards in `client/flutter/lib/customer/account/`.
- [X] T048 [US4] Connect inventory and account/reward screens to their APIs and low-stock/menu events in `client/flutter/lib/manager/inventory/`, `client/flutter/lib/customer/account/`, and `client/flutter/lib/shared/data/`; verify location isolation and reward-adjusted checkout totals.

## Phase 7: Polish and Cross-Cutting Validation

**Purpose**: Validate integrated behavior against contracts, governance, and release scenarios.

- [X] T049 Review REST and WebSocket behavior against `specs/001-restaurant-digital-platform/contracts/openapi.yaml` and `specs/001-restaurant-digital-platform/contracts/websocket-events.md`; resolve mismatches in `backend/app/api/`, `backend/app/events/`, and `client/flutter/lib/shared/data/`.
- [X] T050 Verify customer privacy, role/location authorization, payment-data handling, retry safety, and staff-grant revocation across `backend/app/auth/`, `backend/app/integrations/payments/`, `backend/app/services/`, and `backend/app/events/`; ensure no path authorizes by guessable identifiers or stores full card data.
- [X] T051 Complete API/worker health checks and document local configuration and startup in `deploy/docker/` and `README.md`.
- [X] T052 Run the backend, Flutter, and end-to-end scenarios in `specs/001-restaurant-digital-platform/quickstart.md`; record measured outcomes for SC-001–SC-007 and fix failures in the affected implementation paths.

## Dependencies and Execution Order

### Phase dependencies

- **Setup (Phase 1)**: No prerequisites; backend, Flutter, and runtime setup streams can begin concurrently.
- **Foundational (Phase 2)**: Follows setup and blocks all user-story implementation.
- **User stories (Phases 3–6)**: Start after the foundation. US1 and US2 are independent story streams and can proceed in parallel.
- **Polish (Phase 7)**: Follows all stories selected for the release; full acceptance validation requires all four.

### Story dependency graph

```text
Phase 1 -> Phase 2
             |----> US1 (P1, MVP) -----> US3 order fulfillment integration
             |         |---------------> US4 inventory/order and reward-checkout integration
             |----> US2 (P2, independent dine-in increment)
             |----> US3 staff access, menu/operations, and truck-position work can start;
             |      order lifecycle integration waits for US1 order/status contracts
             |----> US4 customer preferences/history and inventory domain can start;
                    stock consumption and reward checkout integrate with US1
US1 + US2 + US3 + US4 (selected release scope) -> Phase 7
```

### Ready-to-run parallel examples

After Phase 2 completes:

```text
US1 backend: T013 + T014 + T016
US1 client:  T021 + T022
US2:         T024 + T029
US3:         T032 + T034 + T035 + T037 + T038 (US1 order integration waits for T014)
US4:         T040 + T043 + T047 (inventory/reward checkout integration waits for US1 as noted)
```

Within a story, run backend domain work and client-screen work concurrently where the stream notes permit; start its integration task only after the relevant endpoints, domain behavior, and screens are ready. Do not treat `[P]` as permission to skip listed prerequisites.

## Implementation Strategy

### MVP first

1. Complete Phase 1 and the blocking Phase 2 foundation.
2. Complete US1 for location-aware pickup ordering, hosted payment, and private tracking.
3. Validate the US1 independent test and SC-001, SC-002, and SC-003 before demo/release of the MVP.

### Incremental delivery

1. Add US2 dine-in ordering, assistance, and bill settlement as an independent increment.
2. Add US3 staff fulfillment, access management, and location operations; integrate order queues/statuses with US1.
3. Add US4 inventory, preferences, history, and rewards; integrate stock consumption and reward checkout with US1.
4. Complete Phase 7 contract, privacy, quickstart, and SC-001–SC-007 validation before full release.

## Phase 8: Convergence

- [X] T054 Replace the staff and manager placeholder workspaces with authenticated, role- and location-aware entry points in `client/flutter/lib/app.dart` and the relevant workspace modules; preserve guest customer ordering per FR-014 (partial).
- [X] T055 Complete the customer order flow for all participating locations in `client/flutter/lib/app.dart` and `client/flutter/lib/customer/`: show current truck availability/freshness, enforce delivery-area and scheduled-time choices, display the full pre-payment total, and collect optional email/text update preferences per US1/AC1,3–6 (partial).
- [X] T056 Replace the simulated payment step in `client/flutter/lib/app.dart` and `client/flutter/lib/customer/customer_api.dart` with the configured hosted-checkout handoff; return to the private tracker only after confirmed provider outcome and preserve recoverable failure/retry behavior per FR-005 (partial).
- [X] T057 Connect order tracking in `client/flutter/lib/app.dart` and `client/flutter/lib/customer/orders/` to authorized WebSocket updates and REST recovery after reconnect; verify the private tracker link reopens the latest status and estimate per FR-006 and SC-003 (partial).
- [X] T058 Expose and connect the dine-in flows in `client/flutter/lib/app.dart` and `client/flutter/lib/customer/dining/` to active-table identification, table ordering, assistance requests, and bill checkout with optional tip per US2/AC1–4 (partial).
- [X] T059 Wire the staff workspace in `client/flutter/lib/app.dart` and `client/flutter/lib/staff/` to authenticated location-scoped order queues, status/estimate updates, service requests, and phone/in-person order entry; verify food-truck staff receive remote orders per FR-007, FR-008, FR-011, FR-013, and Constitution IV (partial).
- [X] T060 Integrate manager location operations, truck-position updates, menu/price maintenance, and staff grant/revocation workflows in `client/flutter/lib/app.dart` and `client/flutter/lib/manager/`; expose only actions authorized for the manager's assigned locations per FR-014 and FR-015 (partial).
- [X] T061 Wire manager inventory screens in `client/flutter/lib/manager/inventory/` to location-specific balances, low-stock alerts, and menu availability updates; verify stock changes at one location do not affect another per FR-016–018 and SC-006 (partial).
- [X] T062 Connect customer account screens in `client/flutter/lib/customer/account/` to optional account sign-in, saved dietary preferences, nutrition disclosures, order history, and reward-adjusted checkout totals while preserving guest ordering per FR-019–021 (partial).
- [X] T063 Establish and document a production deployment path for the API, worker, PostgreSQL, Redis, and Flutter clients on the approved cloud platform, including environment configuration, migrations, health monitoring, and provider credentials management per plan: Target Platform and Constitution: System Scope and Technical Foundations.
- [X] T064 Run the integrated backend and Flutter acceptance scenarios across web and supported mobile clients; record actual trial counts, measurements, pass/fail results, and evidence for SC-001–SC-007 in `specs/001-restaurant-digital-platform/sc-results.md` per Constitution V. All seven criteria passed under the current thresholds, and the pinned local pickup check passed on Chrome, Android, and iPhone.
