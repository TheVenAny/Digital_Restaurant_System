# Implementation Plan: Restaurant Digital Platform

**Branch**: `001-restaurant-digital-platform` | **Date**: 2026-10-26 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-restaurant-digital-platform/spec.md`

## Summary

Build a browser-based restaurant ordering and operations platform for one restaurant and two food trucks. The initial client will use Flutter for the customer web experience and a custom tablet-oriented dine-in/staff experience. A modular Python FastAPI monolith will expose REST endpoints and native WebSocket updates, with PostgreSQL as the durable system of record and Redis for ephemeral caching and event fan-out. A worker process from the same codebase will handle scheduled and outbound work. Payment, messaging, maps, and cloud hosting remain behind replaceable integrations. Native React Native applications are deferred, consistent with the specification's browser-first assumption; Figma is a design/prototyping tool rather than a runtime dependency.

## Technical Context

**Language/Version**: Python 3.x for the API; Dart/Flutter stable channel for web and tablet clients

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, PostgreSQL driver, Redis client; Flutter with REST and WebSocket support; hosted payment and email/SMS provider adapters

**Storage**: PostgreSQL for customers, staff, roles, locations, menus, orders, payments' provider references, inventory, service requests, rewards, and audit/history records; Redis for transient cache, rate limiting, and WebSocket coordination. MongoDB is not required for the initial release.

**Testing**: pytest for backend unit, API, and integration tests; Flutter unit/widget tests; end-to-end scenarios for customer ordering, staff fulfillment, dine-in service, and manager operations

**Target Platform**: Responsive modern browsers and Flutter-capable restaurant/tablet devices; Dockerized API and worker deployable to an organization-approved AWS or Azure container platform

**Project Type**: Web application with Flutter client and FastAPI backend

**Performance Goals**: Meet the measurable user outcomes in the spec: order status changes visible within one minute for at least 90% of tests; service requests visible to assigned staff within one minute for at least 90% of tests; at least 90% of first-time test customers complete standard pickup ordering including payment within three minutes

**Constraints**: One restaurant and two trucks initially; never store full payment card data; enforce individual staff identities, roles, and location permissions; do not accept unavailable items or times; label truck locations stale after 15 minutes; disclose incomplete nutrition/allergen data; support optional customer accounts; protect order submission against retries/duplicates

**Scale/Scope**: Initial deployment serves one restaurant, two food trucks, customers, and authorized staff/managers. The data model and location authorization must permit adding locations later without cross-location stock or access leakage.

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

**Structure Decision**: Use Flutter Web for customer ordering and a custom role-oriented Flutter tablet experience, sharing API contracts and reusable components where appropriate. Back these clients with a modular FastAPI monolith and a separate worker process from the same codebase. This keeps deployment and transaction boundaries simple while domain logic and provider integrations remain server-side. A React Native app, Figma source files, and provider-specific cloud deployment resources are excluded from this initial source layout.

## Complexity Tracking

No constitution gate violations require justification.
