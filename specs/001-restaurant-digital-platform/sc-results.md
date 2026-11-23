# Measured Outcomes (SC-001–SC-007)

**Task**: T064

**Release verdict**: NOT READY — integrated and human acceptance trials are incomplete

This report separates automated technical evidence from the human and cross-platform trials
required by the success criteria. A passing widget/unit test is supporting evidence, not a
replacement for an end-to-end measurement or a test-customer observation.

## Run metadata

- **Date**: 2026-11-21
- **Validator**: Codex automated validation; human test customers not yet scheduled
- **Host**: macOS 26.3.1 (Apple silicon)
- **Browser**: Google Chrome 157.0.8103.79
- **Flutter**: 3.47.8 stable, Dart 3.13.7
- **Branch / base commit**: `main` / `3762d2c11b999f18e769284d13b6ee6698dde3f5`
- **Working tree**: contains the uncommitted Phase 8 implementation under test
- **Backend runtime**: Docker Engine 29.8.0; API, worker, PostgreSQL 16, and Redis 7
- **Detected clients**: Chrome, macOS desktop, Android emulator, and iPhone 18 Pro simulator
- **Mobile runtime**: Android API 36 client connected to the local backend; iOS 27.2 simulator build and launch succeeded

## Executed technical checks

| Check | Actual result | Evidence |
|---|---|---|
| Flutter static analysis | PASS | `flutter analyze`: no issues, 3.5 seconds |
| Flutter unit/widget suite | PASS | `flutter test`: 83/83 tests passed, 1 minute 42 seconds |
| Flutter web release build | PASS | `flutter build web --release`: completed in 232.7 seconds |
| Android emulator startup | PASS | Fresh API 36 ARM64 emulator started; user confirmed the client and local backend work together |
| Android release bundle | NOT RERUN | Earlier disk/toolchain blocker is cleared, but the release bundle has not been rebuilt in this run |
| iOS runtime/build | PASS | Xcode 27.2 built `Runner.app` for iOS 27.2 and launched it on an iPhone 18 Pro simulator |
| Database migration | PASS | `alembic -c migrations/alembic.ini upgrade head` exited 0 against PostgreSQL 16 |
| API liveness/readiness | PASS | `/api/v1/health` and `/api/v1/ready` returned 200; readiness reported database and Redis healthy |
| Worker startup | PASS | Worker remained running and logged `worker starting` without startup errors |
| Backend test suite | PASS | Docker/Python 3.12: 133/133 tests passed in 4.61 seconds; 2 deprecation warnings |
| Browser-to-API acceptance | BLOCKED | Backend is available, but no qualifying end-to-end browser trial has been observed and recorded |

The host had approximately 130 MB free when the first Android build was attempted. Five stale
Flutter temporary directories containing about 730 MB were removed; available space rose to
about 2.5 GB after cleanup and system reclamation, but the NDK download still exhausted it.
The incomplete 4 KB NDK directory and Flutter crash log created by that attempt were removed.
No project source or user documents were deleted.

Before the backend validation, Docker was sending `backend/.venv` in every build context. Recursive
virtual-environment exclusions reduced the context from roughly 58 MB to under 1 MB. A clean
development install also exposed an invalid future dependency floor (`anyio>=4.17`); lowering the
floor to a supported AnyIO 4 release allowed the complete backend suite to install and pass.

## Results summary

| Outcome | Target | Actual trials | Measured result | Status | Evidence / blocker |
|---|---:|---:|---:|---|---|
| SC-001 | ≥ 90% within 3 minutes | 0 | Not measured | BLOCKED | Requires integrated payment sandbox and first-time human participants |
| SC-002 | ≥ 95% correct location/method/status | 0 | Not measured | BLOCKED | Requires accepted orders in the integrated backend |
| SC-003 | ≥ 90% within 1 minute | 0 | Not measured | BLOCKED | Requires running API, Redis/WebSocket, staff client, and customer client |
| SC-004 | ≥ 90% within 1 minute | 0 | Not measured | BLOCKED | Requires active table assignments and integrated staff/customer clients |
| SC-005 | ≥ 90% ready within tolerance or updated before expiry | 0 | Not measured | BLOCKED | Requires representative timed pickup trials |
| SC-006 | Restaurant + two trucks visible and isolated | 0 | Not measured | BLOCKED | Integrated manager view unavailable; current seed data exposes only one truck |
| SC-007 | ≥ 90% interpret preferences/nutrition correctly | 0 | Not measured | BLOCKED | Requires test-customer comprehension trials |

No success criterion is marked failed because no qualifying acceptance trial was executed.
They remain blocked and unevaluated. T064 must remain unchecked until this table contains real
trial counts and the targets are evaluated.

## Supporting automated coverage

The 83 passing Flutter tests cover important mechanics, including:

- customer browse, checkout, tracking, dine-in, account, preferences, rewards, and nutrition UI
- authorized WebSocket reconnect behavior and REST recovery
- staff queues, status updates, service requests, and staff-entered orders
- manager location operations, truck position, menu/staff management, and isolated inventory
- guest ordering and account sign-out behavior

These tests reduce regression risk but do not establish completion time, human comprehension,
real network propagation latency, provider behavior, or cross-device consistency.

## Required completion run

### Environment preparation

1. Maintain at least 10 GB of free host disk space (about 18 GB was available at the latest check).
2. Keep Docker Desktop running; the backend stack is currently validated locally.
3. Install/repair Android command-line tools and NDK 28.2.13676358, then confirm the Android
   emulator starts.
4. Install full Xcode and CocoaPods, then create an iOS simulator.
5. Start PostgreSQL and Redis, run all Alembic migrations, seed one restaurant and **two** food
   trucks, and start the API and worker.
6. Configure payment and messaging sandboxes. Never use production credentials or real payment
   instruments in acceptance testing.
7. Start Flutter web, Android, and iOS clients from the same commit with the correct
   `API_BASE_URL` for each device.

### Minimum trial matrix

The counts below make the percentages directly evaluable; larger samples are preferable.

| Criterion | Minimum qualifying observations | Pass count needed |
|---|---:|---:|
| SC-001 | 10 first-time test customers | 9 within 3 minutes |
| SC-002 | 20 accepted orders across restaurant and both trucks | 19 correct |
| SC-003 | 10 staff-recorded status changes across web/mobile | 9 within 60 seconds |
| SC-004 | 10 dine-in service requests | 9 visible and correct within 60 seconds |
| SC-005 | 10 representative pickup orders | 9 within tolerance or updated before expiry |
| SC-006 | 1 complete manager review | all 3 locations correct and isolated |
| SC-007 | 10 test-customer interpretation trials | 9 correct |

Use at least one Chrome web run, one Android run, and one iOS run for each applicable customer
flow. Do not count setup attempts, test-data failures, or repeated observations by the same
participant as independent first-time-customer trials.

## Detailed measurement log

Append one row per qualifying observation. Use UTC timestamps and opaque test IDs; do not place
customer names, contact details, access tokens, or payment data in this file.

| Criterion | Trial ID | Platform | Location | Start UTC | End/event UTC | Seconds | Expected | Observed | Pass | Evidence reference |
|---|---|---|---|---|---|---:|---|---|---|---|
| | | | | | | | | | | |

### SC-001: First-time pickup order completion

- **Trials**: 0
- **Completed within 3 minutes**: 0
- **Rate**: not calculated
- **Required evidence**: timer or screen recording from location selection through confirmed
  sandbox payment, plus participant confirmation that no staff assistance was used

### SC-002: Accepted-order correctness

- **Accepted orders checked**: 0
- **Correct location, method, and status**: 0
- **Rate**: not calculated
- **Required evidence**: customer display compared with authoritative API/database record

### SC-003: Status propagation

- **Status changes observed**: 0
- **Visible within 60 seconds**: 0
- **Rate**: not calculated
- **Required evidence**: staff update timestamp and customer WebSocket/UI timestamp, including at
  least one reconnect/REST-recovery observation

### SC-004: Dine-in service requests

- **Requests tested**: 0
- **Visible and correct within 60 seconds**: 0
- **Rate**: not calculated
- **Required evidence**: customer request and assigned staff display timestamps with matching
  table, location, and request state

### SC-005: Pickup readiness and estimates

- **Pickup orders tested**: 0
- **Ready within ten minutes of last shown estimate**: 0
- **Updated before estimate expiry**: 0
- **Rate**: not calculated
- **Required evidence**: last customer-visible estimate, any estimate-update event, and actual
  ready timestamp

### SC-006: Manager operational view

- **Restaurant + Truck 1 + Truck 2 included**: no qualifying run
- **Low stock surfaced correctly**: not measured
- **Location-specific availability correct and isolated**: not measured
- **Required evidence**: manager view and authoritative inventory/menu records for all three
  locations before and after a low-stock change at one location

### SC-007: Preference and nutrition interpretation

- **Trials**: 0
- **Correct interpretation**: 0
- **Rate**: not calculated
- **Required evidence**: participant answers to both questions: (1) whether the item matches the
  saved preference, and (2) whether nutrition/allergen information is known; a preference match
  must not be described as an allergen guarantee

## Release gate

T064 can be checked only after:

- backend tests and the complete integrated stack pass from a clean database,
- web, Android, and iOS acceptance flows are exercised from the same commit,
- all qualifying observations are recorded above,
- SC-001 through SC-007 meet their stated thresholds, and
- failures and exclusions have evidence rather than being silently removed from the sample.
