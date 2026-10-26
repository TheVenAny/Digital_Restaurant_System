# Implementation Plan: Restaurant Digital Platform

**Branch**: `001-restaurant-digital-platform` | **Date**: 2026-10-26 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-restaurant-digital-platform/spec.md`

## Summary

Build a restaurant ordering and operations platform for one restaurant and two food trucks. The initial Flutter client will provide responsive customer web and native iOS/Android mobile experiences, plus custom tablet-oriented dine-in and staff workflows. A modular Python FastAPI monolith will expose REST endpoints and native WebSocket updates, with PostgreSQL as the durable system of record and Redis for ephemeral caching and event fan-out. A worker process from the same codebase will handle scheduled and outbound work. Payment, messaging, maps, and cloud hosting remain behind replaceable integrations. Figma is a design/prototyping tool rather than a runtime dependency.

## Technical Context

**Language/Version**: Python 3.x for the API; Dart/Flutter stable channel for web, iOS, Android, and tablet clients

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, PostgreSQL driver, Redis client; Flutter with REST and WebSocket support; hosted payment and email/SMS provider adapters

**Storage**: PostgreSQL for customers, staff, roles, locations, menus, orders, payments' provider references, inventory, service requests, rewards, and audit/history records; Redis for transient cache, rate limiting, and WebSocket coordination. MongoDB is not required for the initial release.

**Testing**: pytest for backend unit, API, and integration tests; Flutter unit/widget tests and mobile integration/build checks; end-to-end scenarios across browser, mobile, and tablet for customer ordering, staff fulfillment, dine-in service, and manager operations

**Target Platform**: Responsive modern browsers; native iOS and Android phones; Flutter-capable restaurant/tablet devices; Dockerized API and worker deployable to an organization-approved AWS or Azure container platform

**Project Type**: Cross-platform Flutter web/mobile application with FastAPI backend

**Performance Goals**: Meet the measurable user outcomes in the spec: order status changes visible within one minute for at least 90% of tests; service requests visible to assigned staff within one minute for at least 90% of tests; at least 90% of first-time test customers complete standard pickup ordering including payment within three minutes

**Constraints**: One restaurant and two trucks initially; never store full payment card data; enforce individual staff identities, roles, and location permissions; do not accept unavailable items or times; label truck locations stale after 15 minutes; disclose incomplete nutrition/allergen data; support optional customer accounts; protect order submission against retries/duplicates

**Scale/Scope**: Initial deployment serves one restaurant, two food trucks, customer web and mobile clients, and authorized staff/managers using tablets. The data model and location authorization must permit adding locations later without cross-location stock or access leakage.

## Constitution Check

The repository's `.specify/memory/constitution.md` contains unfilled template placeholders rather than ratified project principles. There are therefore no project-specific gates to apply. The plan uses a single client, one API service, and PostgreSQL as the system of record; optional integrations remain adapters and MongoDB is excluded from the initial scope. No constitution violations are identified.

**Gate**: PASS (no ratified principles or project-specific constraints are present to fail).

## Project Structure

### Documentation (this feature)

```text
specs/001-restaurant-digital-platform/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── websocket-events.md
└── tasks.md
```

### Source Code (repository root)

```text
client/
└── flutter/
    ├── lib/
    │   ├── customer/
    │   ├── staff/
    │   ├── manager/
    │   └── shared/
    ├── android/
    ├── ios/
    ├── web/
    └── test/

backend/
├── app/
│   ├── api/                 # REST routes and WebSocket endpoints
│   ├── auth/                # Identity, role and location authorization
│   ├── domain/              # Orders, menus, inventory, tables, rewards
│   ├── integrations/        # Payment, messaging, maps/location adapters
│   ├── services/
│   └── workers/             # Scheduled-order and notification jobs
└── tests/
    ├── unit/
    ├── integration/
    └── contract/

deploy/
└── docker/
```

**Structure Decision**: Use one Flutter codebase to deliver responsive customer experiences on web, iOS, and Android, and role-oriented dine-in/staff workflows on tablets. Share domain-facing client code and API contracts while allowing platform-specific presentation and device integrations where needed. Back all clients with a modular FastAPI monolith and a separate worker process from the same codebase. This keeps deployment and transaction boundaries simple while domain logic and provider integrations remain server-side. Figma source files and provider-specific cloud deployment resources are excluded from this initial source layout.

## Complexity Tracking

No constitution gate violations require justification.
