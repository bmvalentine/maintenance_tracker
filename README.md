# Maintenance Tracker

A local-first app for tracking maintenance history and upcoming service needs — starting with two personal vehicles, designed to extend later to other maintainable things (bicycle, generator, appliances, garage door, 3D printer, coffee equipment).

## Status

Phase 1 is in specification. See [`docs/PHASE-1-SPEC.md`](docs/PHASE-1-SPEC.md) for the full requirements, data model, API surface, and UI plan — that document is the source of truth for what gets built first.

## Phase 1 at a glance

- **Scope:** Cars only (2015 Honda Pilot, 2026 Honda CR-V Hybrid), 2 shared users, runs entirely on a local network
- **Backend:** Python + FastAPI (JSON API), SQLite database
- **Frontend:** React SPA
- **Core features:** Maintenance history logging with cost and warranty/recall coverage tracking, mileage/time-based maintenance schedules with due/overdue indicators, out-of-pocket spend reporting, full JSON backup/restore, CSV export

## Repository layout

```
docs/               Specifications and planning documents
```

Backend and frontend source directories will be added as implementation begins.

## Getting started

Implementation hasn't started yet. Once the backend and frontend scaffolding exist, setup and run instructions will live here.

## Roadmap (post-Phase 1)

- Additional asset types (bicycle, generator, AC units, garage door, 3D printer, coffee equipment)
- iOS app / mobile-friendly remote access
- Cloud hosting for access away from home
- Recall lookup integration (NHTSA)
- Notifications beyond dashboard badges
- Receipt/photo attachments
