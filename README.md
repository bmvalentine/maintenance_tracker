# Maintenance Tracker

A local-first app for tracking maintenance history and upcoming service needs — starting with two personal vehicles, designed to extend later to other maintainable things (bicycle, generator, appliances, garage door, 3D printer, coffee equipment).

## Status

Phase 1 is in progress. See [`docs/PHASE-1-SPEC.md`](docs/PHASE-1-SPEC.md) for the full requirements, data model, API surface, and UI plan — that document is the source of truth for what gets built.

**Done:** data layer (models, migrations, seeded service types), session-based authentication, the core API (assets and car details, maintenance history, and schedules with due-date computation and record auto-linking), and the frontend foundation with a working login.
**Next:** the remaining app screens, then the dashboard and spend report endpoints, JSON backup/restore, and CSV export.

## Phase 1 at a glance

- **Scope:** Cars only (2015 Honda Pilot, 2026 Honda CR-V Hybrid), 2 shared users, runs entirely on a local network
- **Backend:** Python + FastAPI (JSON API), SQLAlchemy 2.0, SQLite, Alembic migrations
- **Frontend:** React SPA (Vite + TypeScript, CSS modules)
- **Core features:** Maintenance history logging with cost and warranty/recall coverage tracking, meter/time-based maintenance schedules with due/overdue indicators, out-of-pocket spend reporting, full JSON backup/restore, CSV export

## Repository layout

```
docs/          Specifications and planning documents
backend/       FastAPI application, SQLAlchemy models, Alembic migrations, tests
frontend/      React SPA: Vite, TypeScript, CSS modules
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

### A few API behaviours worth knowing

These follow from the spec but are easy to trip over:

- **The odometer only goes up on its own.** Logging a back-dated service record never
  lowers `current_meter_reading`, and neither does deleting a record. To correct a
  mistyped reading, `POST /api/assets/{id}/meter-reading` with `"allow_decrease": true`.
- **Schedules are computed, not stored.** `next_due_date`, `next_due_meter_reading`, and
  `status` are derived on every read, so they cannot drift from the records behind them.
- **A schedule with no baseline reports `unknown`, not `ok`.** Give it a
  `last_performed_date` / `last_performed_meter_reading`, or log the first service.
- **Records link themselves to schedules** by asset and service type. Pinning a specific
  record by hand (`last_performed_record_id`) opts that schedule out of auto-linking;
  setting it back to `null` opts it in again.

### Running the frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

The app is at http://localhost:5173. Vite proxies `/api` to the backend on port
8000, which keeps the SPA same-origin with the API so the session cookie behaves
in development exactly as it will in the built app.

```bash
npm run build    # type-check and produce dist/
npm run lint
```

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
