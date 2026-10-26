# Implementation Plan: Restaurant Digital Platform

**Branch**: `001-restaurant-digital-platform` | **Date**: 2026-10-26 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-restaurant-digital-platform/spec.md`

## Summary

Build a restaurant ordering and operations platform for one restaurant and two food trucks. The initial Flutter client will provide responsive customer web and native iOS/Android mobile experiences, plus custom tablet-oriented dine-in and staff workflows. A modular Python FastAPI monolith will expose REST endpoints and native WebSocket updates, with PostgreSQL as the durable system of record and Redis for ephemeral caching and event fan-out. A worker process from the same codebase will handle scheduled and outbound work. Payment, messaging, maps, and cloud hosting remain behind replaceable integrations. Figma is a design/prototyping tool rather than a runtime dependency.

## Technical Context

**Language/Version**: Python 3.x for the API; Dart/Flutter stable channel for web, iOS, Android, and tablet clients

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, PostgreSQL driver, Redis client; Flutter with REST and WebSocket support; Stripe or Square payment adapter; email/SMS provider adapters

**Storage**: PostgreSQL for customers, staff, roles, locations, menus, orders, payments' provider references, ingredient-level inventory tracked per location, service requests, rewards, and audit/history records; meal customizations reference the ingredients they consume. Redis is for transient cache, rate limiting, and WebSocket coordination. MongoDB is not required for the initial release.

**Testing**: pytest for backend unit, API, and integration tests; Flutter unit/widget tests and mobile integration/build checks; end-to-end scenarios across browser, mobile, and tablet for customer ordering, staff fulfillment, dine-in service, and manager operations. Validation covers location routing and location-specific menu/inventory availability, ingredient consumption and low-stock alerts, role and location permissions, payment and duplicate-submission behavior, kitchen status and service-request event propagation, scheduled-order preparation notifications, and remote food-truck order receipt.

**Target Platform**: Responsive modern browsers; native iOS and Android phones; Flutter-capable restaurant/tablet devices; Dockerized API and worker deployable to an organization-approved AWS or Azure container platform

**Project Type**: Cross-platform Flutter web/mobile application with FastAPI backend

**Performance Goals**: Meet the measurable user outcomes in the spec: order status changes visible within one minute for at least 90% of tests; service requests visible to assigned staff within one minute for at least 90% of tests; at least 90% of first-time test customers complete standard pickup ordering including payment within three minutes

**Constraints**: One restaurant and two trucks initially; route each order to its intended location and track inventory/menu availability per location; meal customizations consume ingredient-level inventory and low-stock conditions notify administrators; food trucks receive remote orders through the system; scheduled orders trigger preparation notifications at the appropriate time; never store full payment card data; enforce individual staff identities, roles, and location permissions; do not accept unavailable items or times; label truck locations stale after 15 minutes; disclose incomplete nutrition/allergen data; support optional customer accounts; protect order submission against retries/duplicates

**Scale/Scope**: Initial deployment serves one restaurant, two food trucks, customer web and mobile clients, and authorized staff/managers using tablets. The data model and location authorization must permit adding locations later without cross-location stock or access leakage.

## Constitution Check

The repository's `.specify/memory/constitution.md` defines binding principles and technical foundations; its ratification-date placeholder does not remove those requirements. This plan aligns with the Flutter client, FastAPI backend, WebSocket updates, PostgreSQL and Redis storage, Docker packaging, AWS or Azure deployment, and Stripe or Square payment foundations. Its location-aware domain model routes orders and tracks ingredient inventory per location; role and location permissions protect staff operations; WebSocket and worker workflows support status updates, service alerts, remote food-truck orders, and scheduled-order preparation notifications. The validation plan explicitly covers the affected location, inventory, permission, payment, and real-time behaviors.

**Gate**: PASS, subject to implementation and review demonstrating the stated acceptance and validation criteria. Constitution compliance is a required feature gate, not an assumption based on architecture alone.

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

No constitution exceptions are proposed. The constitution's requirements are carried into the architecture, constraints, and validation plan above.
