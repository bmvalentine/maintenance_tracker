# Architecture — end of Phase 1

How the system is put together, as built. For what it does, see the
[User Guide](USER-GUIDE.md); for running it, [Running Maintenance Tracker](RUNNING.md);
for why the requirements are what they are, [the Phase 1 spec](PHASE-1-SPEC.md).

The diagrams below are Mermaid and render directly on GitHub.

---

## Contents

- [The shape of it](#the-shape-of-it)
- [Backend layers](#backend-layers)
- [Data model](#data-model)
- [What is stored versus what is computed](#what-is-stored-versus-what-is-computed)
- [Request lifecycle](#request-lifecycle)
- [Deployment modes](#deployment-modes)
- [Runtime state](#runtime-state)
- [Module map](#module-map)
- [Decisions worth knowing](#decisions-worth-knowing)
- [Backlog: what to revisit as this grows](#backlog-what-to-revisit-as-this-grows)

---

## The shape of it

One SQLite database, one Python process, one React app. Nothing leaves the machine, and
there is no service to depend on.

```mermaid
flowchart TD
    subgraph browser["Browser"]
        spa["React SPA<br/>screens · components · api/client.ts"]
    end

    subgraph server["Python process — FastAPI"]
        mw["Middleware<br/>signed session cookie · CORS"]
        routes["API routes · /api/*"]
        services["Services · business rules"]
        models["SQLAlchemy models"]
    end

    cli["CLI<br/>app.cli"]
    alembic["Alembic<br/>migrations"]
    db[("SQLite<br/>data/maintenance.db")]

    spa -->|"HTTP + JSON, session cookie"| mw
    mw --> routes
    routes --> services
    services --> models
    models --> db
    cli --> services
    alembic -->|"schema"| db
```

The CLI bypasses HTTP entirely and talks to the same services, which is why account
creation works before anyone can sign in. Alembic owns the schema; nothing else creates
tables. In single-port mode the same Python process also serves the compiled frontend —
see [Deployment modes](#deployment-modes).

---

## Backend layers

Four layers, each depending only on the one beneath it. The point of the split is that
business rules live in exactly one place and can be tested without HTTP.

```mermaid
flowchart TD
    deps["Dependencies · app/api/deps.py<br/>CurrentUser · DbSession"]
    routes["Routes · app/api/routes<br/>auth · system · reference · assets · records<br/>schedules · dashboard · reports · transfer"]
    schemas["Schemas · app/schemas<br/>Pydantic v2 — validation, serialisation, API contract"]
    services["Services · app/services<br/>auth · assets · records · schedules<br/>dashboard · reports · backup · csv_export"]
    models["Models · app/models<br/>SQLAlchemy 2.0 declarative · Money · UtcDateTime"]
    db[("SQLite")]

    deps -.->|"injected into"| routes
    routes -->|"validates with"| schemas
    routes --> services
    services --> models
    models --> db
```

**Routes** are thin. They handle HTTP concerns — status codes, headers, query parameters —
and delegate. **Schemas** define the wire format and validate it, so a service never sees a
malformed payload. **Services** hold the rules: what happens to the odometer when a record
is logged, when a schedule counts as overdue, what a restore may and may not do.
**Models** describe the tables and their relationships, and nothing else.

Two custom SQLAlchemy types in `app/core/types.py` do quiet but important work. `Money`
stores currency as integer cents, so no total is ever the victim of binary floating point.
`UtcDateTime` guarantees every timestamp is timezone-aware UTC on the way in and out,
rather than trusting SQLite to remember.

---

## Data model

Six tables. `assets` is the spine; everything else hangs off it.

```mermaid
erDiagram
    USERS ||--o{ MAINTENANCE_RECORDS : "logged"
    ASSETS ||--o| CAR_DETAILS : "has"
    ASSETS ||--o{ MAINTENANCE_RECORDS : "history"
    ASSETS ||--o{ MAINTENANCE_SCHEDULES : "rules"
    SERVICE_TYPES ||--o{ MAINTENANCE_RECORDS : "classifies"
    SERVICE_TYPES ||--o{ MAINTENANCE_SCHEDULES : "classifies"
    MAINTENANCE_RECORDS |o--o{ MAINTENANCE_SCHEDULES : "baseline for"

    USERS {
        int id PK
        string username UK
        string password_hash
        string display_name
    }

    ASSETS {
        int id PK
        enum type "car"
        string name
        bool active "false = archived"
        int current_meter_reading "high-water mark"
        enum meter_unit "NULL = no meter"
    }

    CAR_DETAILS {
        int asset_id PK,FK
        int year
        string make
        string model
        string vin UK
        string license_plate
        date purchase_date
        int purchase_odometer
    }

    SERVICE_TYPES {
        int id PK
        string key UK
        string label
        bool is_builtin
        int sort_order
    }

    MAINTENANCE_RECORDS {
        int id PK
        int asset_id FK
        int service_type_id FK
        date service_date
        int meter_reading
        string provider
        enum coverage_type "who paid"
        money total_cost "integer cents"
        string campaign_or_ro_number
        int created_by_id FK
    }

    MAINTENANCE_SCHEDULES {
        int id PK
        int asset_id FK
        int service_type_id FK
        int interval_meter
        int interval_days
        enum due_rule
        int last_performed_record_id FK "baseline"
        date last_performed_date "manual baseline"
        int last_performed_meter_reading "manual baseline"
        bool manual_link "pinned, not auto"
        bool active
    }
```

The relationship worth staring at is the last one: a schedule points at the record that
serves as its baseline. That single foreign key is what connects the *history* half of the
app to the *what's due* half, and it is normally maintained automatically.

Deletion behaviour is deliberate. Deleting an asset cascades to its details, records, and
schedules. Deleting a record sets any schedule's `last_performed_record_id` to `NULL`
rather than destroying the schedule. Service types and users are `RESTRICT` — history must
not lose the meaning of what was done or who logged it.

---

## What is stored versus what is computed

The most consequential decision in the backend.

| Stored | Computed on every read |
|---|---|
| Records — dates, mileage, cost, coverage | `next_due_date`, `next_due_meter_reading` |
| Schedule intervals and baselines | `meter_remaining`, `days_remaining` |
| `assets.current_meter_reading` | `status` — ok, due soon, overdue, unknown |

Due dates and statuses are derived in `services/schedules.py` each time they are asked
for, never written to a column. They therefore cannot drift out of step with the records
behind them — there is no cache to invalidate and no nightly job to run. The cost is
recomputation on every read, which for a handful of cars is free.

The same reasoning drives auto-linking. A schedule finds its baseline by looking for the
newest record on the same asset with the same service type, so logging an oil change
updates the oil schedule without anything being told to. Pinning a specific record sets
`manual_link`, which opts that schedule out; clearing it opts back in.

---

## Request lifecycle

Logging a service, which is the busiest path in the app and the one with side effects.

```mermaid
sequenceDiagram
    participant U as Browser
    participant M as SessionMiddleware
    participant R as records route
    participant D as deps
    participant S as records service
    participant DB as SQLite

    U->>M: POST /api/assets/1/records
    M->>M: verify signed cookie
    M->>R: request + session
    R->>D: CurrentUser, DbSession
    D->>DB: load user by session id
    DB-->>D: user
    D-->>R: user + session

    Note over R: Pydantic validates the body
    R->>S: create_record(...)
    S->>DB: insert record
    S->>DB: raise odometer if higher
    S->>DB: re-link matching schedule
    DB-->>S: committed
    S-->>R: record
    R-->>U: 201 + JSON

    Note over U: dashboard and schedule<br/>statuses recomputed on next read
```

The three writes happen in one transaction, so a service is never half-logged. If the
session cookie names a user who no longer exists — which is exactly what a JSON restore
produces — `deps.py` clears the cookie and returns 401 rather than failing every
subsequent request.

---

## Deployment modes

The same application object, reached two different ways.

```mermaid
flowchart LR
    subgraph dev["Development — scripts/dev.sh"]
        direction TB
        b1["Browser<br/>localhost:5173"] --> v["Vite dev server<br/>:5173"]
        v -- "HMR" --> b1
        v -- "proxy /api" --> u1["uvicorn --reload<br/>:8000"]
    end

    subgraph prod["Normal use — scripts/serve.sh"]
        direction TB
        b2["Browser<br/>127.0.0.1:8000"] --> u2["uvicorn :8000"]
        u2 --> d["frontend/dist<br/>served by static.py"]
    end
```

In development, Vite serves the page and proxies `/api` to the backend. That keeps the
browser on a single origin, so the session cookie is first-party exactly as it will be in
the built app — the alternative, talking to `:8000` directly, would make every request
cross-site and the cookie would behave differently in development than in production.

In normal use there is no Vite at all. `static.py` mounts the compiled bundle and serves
`index.html` for anything that is not an API route, so client-side routing works on a hard
refresh. Two details make that safe: unknown `/api/*` paths get a 404 rather than falling
through to the SPA shell, and the build emits to `dist/static/` rather than the usual
`dist/assets/`, because `/assets/:id` is already a client route in this app.

---

## Runtime state

Everything mutable lives in one relocatable directory:

```
data/
├── maintenance.db          SQLite database
├── .secret_key             generated on first run, signs session cookies
└── backups/
    └── pre-import-*.json   automatic snapshot taken before every restore
```

`MT_DATA_DIR` moves the whole set together, which is what makes a scratch install genuinely
separate — its own data, its own accounts, its own signing key, so a session from one is
not valid against the other. Alembic reads the same setting, so migrations follow rather
than drifting onto the wrong file.

---

## Module map

| Path | Responsibility |
|---|---|
| `app/main.py` | Builds the app: middleware, routers, SPA mount, startup logging |
| `app/config.py` | Settings from `MT_*` env vars or `.env`; database labelling |
| `app/db.py` | Engine, session factory, `get_db` dependency |
| `app/core/types.py` | `Money` and `UtcDateTime` column types |
| `app/core/security.py` | Argon2 password hashing |
| `app/core/errors.py` | Domain exceptions mapped to HTTP status codes |
| `app/api/deps.py` | `CurrentUser` and `DbSession` dependencies |
| `app/api/routes/` | HTTP surface, one module per resource |
| `app/schemas/` | Pydantic request and response models |
| `app/services/` | Business rules |
| `app/models/` | SQLAlchemy tables and relationships |
| `app/static.py` | Serving the built SPA in single-port mode |
| `app/seed.py` | Built-in service types and the per-asset-type schedule templates |
| `app/cli.py` | Account management, seeding, database bootstrap |
| `frontend/src/api/` | Typed client and the TypeScript mirror of the API contract |
| `frontend/src/auth/` | Session context and the route guard |
| `frontend/src/screens/` | One module per screen |
| `frontend/src/components/` | Shared UI, including the primitives in `ui/` |
| `frontend/src/lib/` | Formatting, status vocabulary, the `useAsync` hook |

---

## Decisions worth knowing

**Sessions are signed cookies, not server-side records.** There is no session table, which
keeps the app stateless between requests. The consequence is that a cookie cannot be
revoked before it expires — signing out clears it in the browser, but a copy taken
beforehand stays valid. Acceptable for two trusted users on a home network; it would need
a server-side session version before this were exposed more widely.

**The odometer is a high-water mark.** It only rises on its own. A back-dated record never
drags it backwards, and neither does deleting a record. Lowering it requires an explicit
`allow_decrease`, because a mistyped reading would otherwise silently invalidate every
mileage-based schedule at once.

**"What was done" is separate from "who paid".** Service type and coverage type are
independent columns, so a recall is a real brake job that somebody else funded rather than
a category of its own. Reports filter on coverage; history shows everything.

**A schedule with no baseline reports `unknown`, not `ok`.** The app distinguishes "not due"
from "cannot tell", because quietly reporting the second as the first is how a missed
service happens.

**The asset/details split is the extension point.** `assets` carries what everything
maintainable has — a name, a meter, notes — while `car_details` carries what only cars
have. Adding bicycles in a later phase means a new details table and a new template set,
not a schema rewrite. The generic `meter_reading` and `interval_meter` naming throughout
the backend exists for the same reason, with "odometer" appearing only in car-facing UI.

**Backups include password hashes.** A restore is meant to be genuine disaster recovery,
and omitting hashes would lock both users out of the app they were trying to recover. That
makes a backup file as sensitive as the database itself, and it is why a restore replaces
rather than merges.

---

## Backlog: what to revisit as this grows

Every decision above was right for two trusted people on a home network. None of them are
wrong yet. This list exists so that a future change in scale or exposure — more users, a
phone on cellular data, a machine that isn't yours — has a place to land as a deliberate
decision instead of a surprise. Nothing here is scheduled; it's here to be picked up when
its trigger actually occurs.

### Security

- **Sessions cannot be revoked before they expire.** Covered under
  [Decisions worth knowing](#decisions-worth-knowing) above. Fix is a server-side session
  table (or a session version number on `User`, bumped on password change and checked
  per-request) so a sign-out or password change actually invalidates a cookie taken
  earlier, not just the one in the current browser.
  **Trigger:** before a device outside your own control could plausibly hold a session —
  a shared or public computer, or exposure beyond the LAN.

- **No login rate limiting.** `/api/auth/login` will attempt an Argon2 verify as many
  times as it's asked to. Argon2's own cost is the only friction. Fine when the only
  people who can reach the port are the two people who live with the database.
  **Trigger:** the app becomes reachable from anywhere other than your home network.

- **Cookies are sent over plain HTTP.** `https_only=False` is set deliberately (§3: LAN
  only), and a secure cookie would simply stop being sent at all under the current setup.
  Turning this on requires TLS in front of the app first — plausibly a reverse proxy like
  Caddy or nginx doing the certificate, with the app remaining as it is behind it.
  **Trigger:** reachable from outside the home network, at all.

- **No CSRF-specific defence.** `SameSite=Lax` on the session cookie already blocks the
  classic cross-site form-post attack, and every state-changing request requires a JSON
  content type that a plain HTML form cannot send. Worth a real audit rather than reasoning
  about it from here, if the trust model ever changes.
  **Trigger:** before treating the app as safe to expose beyond the LAN.

### Data and scale

- **SQLite is a single file with a single writer.** Entirely adequate for two people and a
  handful of assets — this is the same reasoning that makes SQLite the right choice for
  Phase 1 at all. A move to Postgres would matter if either concurrent write volume or
  the need to run more than one app process at once shows up.
  **Trigger:** noticeable write contention, or wanting more than one server process.

- **Dashboard and schedule status are computed fresh on every request**, over every active
  asset and its schedules — see
  [What is stored versus what is computed](#what-is-stored-versus-what-is-computed). Free
  at car-and-bicycle scale; would want caching or a materialised column if the asset count
  ever ran into the hundreds.
  **Trigger:** the dashboard becomes perceptibly slow to load.

- **Backup and restore hold the entire database in memory as one JSON document.** Fine at
  the size two vehicles' history reaches. A larger install would want to stream both
  directions rather than build one payload.
  **Trigger:** an export takes long enough, or is big enough, to notice.

- **No scheduled, automatic, off-machine backups.** The safety net today is the
  pre-restore snapshot plus whatever backup regime you apply to the whole machine — see
  [Backups](RUNNING.md#backups). There is nothing yet that takes a JSON export on a
  schedule and puts it somewhere other than this machine.
  **Trigger:** before this is the only copy of data you'd actually mind losing.

### Operability

- **No CI.** Tests and linting run locally (`pytest`, `ruff`) but nothing runs them on
  push or before a merge. Cheap to add and worth doing before more than one person is
  contributing changes.
  **Trigger:** a second contributor, or a change that breaks something local testing
  didn't catch.

- **No structured logging or metrics beyond the startup line naming the database.**
  Sufficient for a process you can watch in a terminal. A background service — say, run as
  a login item or a system daemon rather than a terminal you're looking at — would want
  actual log output to check after the fact.
  **Trigger:** the app runs unattended, rather than in a terminal you started yourself.

- **Records are hard-deleted.** Deleting a record removes it outright; a linked schedule
  falls back to `NULL` rather than the deletion being undoable (short of a database
  restore). A soft-delete or an edit/delete audit trail would recover this without giving
  up the simplicity of the current model.
  **Trigger:** a delete-by-mistake that a backup didn't happen to cover.

### Product surface

- **Two fixed accounts, created only via the CLI.** Correct for §3's "2 shared users, full
  access." Self-service account creation, or per-account permissions, would be new scope
  driven by a new requirement, not a gap in what exists.
  **Trigger:** a third person needs their own account, or accounts stop being fully shared.

- **One asset type.** The `assets` / `car_details` split exists specifically so this is
  additive — see [Decisions worth knowing](#decisions-worth-knowing) — but it is still a
  new details table, a new schedule template set, and new screens per asset type, not a
  configuration flag.
  **Trigger:** the first non-car asset actually gets added, per the roadmap in the
  [README](../README.md#roadmap).
