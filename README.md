# Maintenance Tracker

A local-first app for tracking maintenance history and upcoming service needs — starting with two personal vehicles, designed to extend later to other maintainable things (bicycle, generator, appliances, garage door, 3D printer, coffee equipment).

## Status

**Phase 1 is complete.** Every screen and endpoint in the spec is built and tested. See
[`docs/PHASE-1-SPEC.md`](docs/PHASE-1-SPEC.md) for the full requirements, data model, API
surface, and UI plan — that document is the source of truth for what got built.

That covers the data layer and migrations, session authentication, cars and their service
history, schedules with computed due dates and record auto-linking, the dashboard, the
out-of-pocket spend report, and JSON backup/restore plus CSV export.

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
scripts/       dev.sh (development), serve.sh (single-port build), newdb.sh (scratch database)
data/          Runtime state: SQLite file, backup snapshots, session key (gitignored)
```

## Getting started

Requires Python 3.12+ (developed on 3.14) and Node 20+. From the repository root:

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

## Running it

Two ways, depending on whether you're using the app or working on it.

### Just use it

```bash
./scripts/serve.sh
```

Builds the frontend and serves the whole app from **http://127.0.0.1:8000** — the API
serves the compiled SPA itself, so there's one port, no proxy, and no CORS. Add
`--host 0.0.0.0` to reach it from another device on your home network, or set `MT_PORT`
to use a different port.

### Work on it

```bash
./scripts/dev.sh
```

Runs the API on :8000 with auto-reload and Vite on :5173 with hot module reload. Use
**http://localhost:5173**; Vite proxies `/api` through to the backend, which keeps the SPA
same-origin with the API so the session cookie behaves exactly as it will in the built
app. Ctrl-C stops both.

Either way, interactive API docs are at `/docs` on the backend's port.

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

### Running the pieces by hand

The scripts above are only convenience wrappers:

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev
cd frontend && npm run build    # type-check and produce dist/
cd frontend && npm run lint
```

The backend serves `frontend/dist` automatically when that directory exists, which is what
makes the single-port mode work. If it doesn't exist, the backend just serves the API.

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
or backing up the app is a matter of copying that directory. A real environment
variable beats a value in `.env`, so `.env` can hold your usual setup while a one-off
export overrides it.

## Experimenting without risking your real data

`MT_DATA_DIR` relocates the database, the backup snapshots, and the session key
together, giving you a completely separate install. Alembic reads the same setting, so
migrations follow it rather than drifting onto the wrong file.

```bash
./scripts/newdb.sh                 # bootstrap a scratch database in data-dev/
cd backend && MT_DATA_DIR="$PWD/../data-dev" .venv/bin/python -m app.cli create-user barry --display-name "Barry"
MT_DATA_DIR="$PWD/data-dev" ./scripts/dev.sh
```

To experiment against realistic data rather than an empty database, export a JSON
backup from **Settings** in the running app and restore it into the scratch one.

**Both the API and the CLI print which database they opened**, because the default is
the real one — forgetting the variable in a terminal is the way an experiment ends up
on live data:

```
Database: /path/to/Maintenance_Tracker/data/maintenance.db  (default)
Database: /path/to/Maintenance_Tracker/data-dev/maintenance.db  (MT_DATA_DIR override)
```

The CLI writes that line to stderr, so piping something like `list-users` still gets
just the users. `data-*/` is gitignored, and `newdb.sh` refuses to target `data/`.

## Backup and restore

Phase 1's backup strategy is the SQLite file plus manual JSON exports (§10 of the spec).
Copying `data/` captures everything.

From **Settings** in the app you can download a full JSON backup, download the service
history as CSV, or restore from a backup file. Two things to know about restoring:

- It **replaces everything**, rather than merging. That is deliberate — it exists for
  disaster recovery and rehosting, not for combining two databases.
- Your current data is written to a timestamped file in `data/backups/` immediately
  before the restore is applied, so picking the wrong file is recoverable. You are signed
  out afterwards, because the accounts have been replaced.

JSON backups include password hashes so that a restore is immediately usable, which makes
a backup file as sensitive as the database itself. CSV is the human-readable one and is
never used for restoring.

## Roadmap (post-Phase 1)

- Additional asset types (bicycle, generator, AC units, garage door, 3D printer, coffee equipment)
- iOS app / mobile-friendly remote access
- Cloud hosting for access away from home
- Recall lookup integration (NHTSA)
- Notifications beyond dashboard badges
- Receipt/photo attachments
