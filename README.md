# Maintenance Tracker

A local-first app for tracking maintenance history and upcoming service needs — starting with two personal vehicles, designed to extend later to other maintainable things (bicycle, generator, appliances, garage door, 3D printer, coffee equipment).

## Status

Phase 1 is in progress. See [`docs/PHASE-1-SPEC.md`](docs/PHASE-1-SPEC.md) for the full requirements, data model, API surface, and UI plan — that document is the source of truth for what gets built.

**Done:** data layer (models, migrations, seeded service types) and session-based authentication.
**Next:** asset CRUD, maintenance records, schedules and due-date logic, dashboard, reports, export/import, then the React frontend.

## Phase 1 at a glance

- **Scope:** Cars only (2015 Honda Pilot, 2026 Honda CR-V Hybrid), 2 shared users, runs entirely on a local network
- **Backend:** Python + FastAPI (JSON API), SQLAlchemy 2.0, SQLite, Alembic migrations
- **Frontend:** React SPA (Vite + TypeScript) — not started yet
- **Core features:** Maintenance history logging with cost and warranty/recall coverage tracking, meter/time-based maintenance schedules with due/overdue indicators, out-of-pocket spend reporting, full JSON backup/restore, CSV export

## Repository layout

```
docs/          Specifications and planning documents
backend/       FastAPI application, SQLAlchemy models, Alembic migrations, tests
frontend/      React SPA (not started yet)
data/          Runtime state: SQLite file, backup snapshots, session key (gitignored)
```

## Getting started

Requires Python 3.12+ (developed on 3.14). From the repository root:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Create the database and seed the built-in service type vocabulary:

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli seed
```

Create the two accounts. Omitting `--password` prompts for it, which keeps it out of your shell history:

```bash
.venv/bin/python -m app.cli create-user barry --display-name "Barry"
.venv/bin/python -m app.cli create-user brandy --display-name "Brandy Valentine"
```

Run the API:

```bash
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Interactive API docs are at http://127.0.0.1:8000/docs. To reach the API from another
device on your home network, add `--host 0.0.0.0`.

### Other CLI commands

```bash
.venv/bin/python -m app.cli list-users
.venv/bin/python -m app.cli reset-password barry
.venv/bin/python -m app.cli init-db        # create tables without Alembic, for a scratch DB
```

### Tests and linting

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format .
```

### Configuration

All settings are optional and read from `MT_`-prefixed environment variables or
`backend/.env`. See [`backend/.env.example`](backend/.env.example) for the full list.
By default everything mutable lives in `data/` at the repository root, so relocating
or backing up the app is a matter of copying that directory.

## Backup

Phase 1's backup strategy is the SQLite file plus manual JSON exports (§10 of the spec).
Copying `data/` captures everything. Note that JSON backups include password hashes so
that a restore is immediately usable, which makes backup files as sensitive as the
database itself.

## Roadmap (post-Phase 1)

- Additional asset types (bicycle, generator, AC units, garage door, 3D printer, coffee equipment)
- iOS app / mobile-friendly remote access
- Cloud hosting for access away from home
- Recall lookup integration (NHTSA)
- Notifications beyond dashboard badges
- Receipt/photo attachments
