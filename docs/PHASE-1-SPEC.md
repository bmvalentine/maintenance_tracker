# Maintenance Tracker — Phase 1 Specification

**Status:** Finalized — ready for implementation kickoff
**Last updated:** 2026-07-28

This document is the single source of truth for Phase 1 implementation. It supersedes any prior chat discussion. All open items have been resolved (see §11 for a decisions log).

---

## 1. Vision

Track maintenance history and upcoming service needs, starting with two personal vehicles, in a way that generalizes to other maintainable things (bicycle, generator, appliances, garage door, 3D printer, coffee equipment) in later phases without a data model rewrite.

**Phase 1 focus:** Cars only, running entirely on local infrastructure, shared by two users.

---

## 2. Scope

### 2.1 In scope for Phase 1

- Two users, shared household data, equal access (no roles/permissions)
- CRUD for car assets
- Maintenance history log (service records) with cost and coverage tracking
- Maintenance schedules with mileage- and/or time-based due dates
- Dashboard showing overdue / due-soon items across both cars
- Odometer tracking (updated via service records or standalone update)
- Simple report: total out-of-pocket cost per car
- Full backup/restore via JSON export/import
- CSV export of maintenance history
- Runs locally (localhost / home network); no cloud dependency

### 2.2 Explicitly out of scope for Phase 1

Architected for, but not built now:

- Non-car asset types (bicycle, generator, appliances, etc.) — data model must not preclude these
- iOS native app
- Cloud hosting / remote access outside home network
- Recall lookup API integration (NHTSA or similar)
- Email / push notifications (dashboard badges only)
- Receipt/photo attachments
- Cost breakdown (parts/labor/tax) — total cost only
- Extended warranty coverage type (not needed for current vehicles; see §4.3)

---

## 3. Users & Access

| Decision | Value |
|---|---|
| Number of users | 2, fixed for Phase 1 |
| Users | Barry (primary), Brandy Valentine |
| Access model | Full shared access — both users see and edit all assets and history, no per-car ownership distinction |
| Roles/permissions | None — equal access |
| Authentication | Simple username/password login, session-based |
| Audit trail | Every record stores `created_by` (user) and `created_at`/`updated_at` timestamps |
| Network scope | Local machine / home Wi-Fi only for Phase 1 (localhost or LAN IP); remote/cloud access deferred to a later phase |

---

## 4. Data Model

### 4.1 Entity overview

```
User
Asset (type = "car" in Phase 1)
MaintenanceRecord  (history — what happened)
MaintenanceSchedule (what's due next)
```

### 4.2 `User`

| Field | Type | Notes |
|---|---|---|
| id | int/UUID | primary key |
| username | string | unique |
| password_hash | string | never store plaintext |
| display_name | string | shown in UI ("recorded by") |
| created_at | datetime | |

### 4.3 `Asset`

Generalized entity; Phase 1 only creates `type = "car"`, but schema supports future types via a flexible-but-typed approach (see §4.6).

| Field | Type | Notes |
|---|---|---|
| id | int/UUID | primary key |
| type | enum | `car` in Phase 1; extensible enum |
| name | string | user-friendly label, e.g. "Barry's CR-V" |
| active | bool | soft-archive instead of delete |
| notes | text | optional |
| created_at / updated_at | datetime | |

Car-specific fields (Phase 1; stored either as dedicated columns or a `car_details` sub-table):

| Field | Type | Notes |
|---|---|---|
| year | int | |
| make | string | |
| model | string | |
| vin | string | optional, unique if provided |
| license_plate | string | optional |
| current_odometer | int | miles; updated by service records or manually |
| purchase_date | date | optional |
| purchase_odometer | int | optional, baseline |

**Seed data (Phase 1 cars):**

| | Year | Make | Model |
|---|---|---|---|
| Car 1 | 2015 | Honda | Pilot |
| Car 2 | 2026 | Honda | CR-V Hybrid |

VIN, license plate, current odometer, and purchase details to be entered by the user through the "Add car" UI rather than hard-coded — the table above is for planning/seeding context only.

**Units:** Miles and USD. Confirmed for Phase 1 — no unit-switching UI.

### 4.4 `MaintenanceRecord` (history)

| Field | Type | Notes |
|---|---|---|
| id | int/UUID | primary key |
| asset_id | FK → Asset | |
| service_date | date | required |
| odometer | int | required for cars; updates `Asset.current_odometer` if newer |
| service_type | enum/string | oil change, tire rotation, brake service, inspection, recall, other, etc. — user-extensible list |
| provider | string | "DIY", shop/dealer name |
| coverage_type | enum | see below; required |
| total_cost | decimal | required; `0.00` valid (e.g. warranty/recall) |
| campaign_or_ro_number | string | optional; relevant for warranty/recall |
| notes | text | optional |
| created_by | FK → User | who logged it |
| created_at / updated_at | datetime | |

**`coverage_type` enum:**

| Value | Meaning |
|---|---|
| `out_of_pocket` | Paid by user (default) |
| `manufacturer_warranty` | Factory warranty covered it |
| `recall` | Manufacturer recall campaign |
| `goodwill` | Dealer/OEM covered as courtesy |
| `other` | Catch-all (e.g. insurance) |

*Note:* `extended_warranty` intentionally **omitted** — confirmed not applicable to either current vehicle. Enum is easy to extend later if a car with an extended plan is added.

**Design rule:** `service_type` (what was done) and `coverage_type` (who paid) are independent fields — never conflate "recall" as a service type with "recall" as a coverage type. A record can be e.g. service_type=`brake_service`, coverage_type=`recall`.

### 4.5 `MaintenanceSchedule` (what's due)

| Field | Type | Notes |
|---|---|---|
| id | int/UUID | primary key |
| asset_id | FK → Asset | |
| service_type | string | matches `MaintenanceRecord.service_type` vocabulary |
| interval_miles | int | nullable — mileage-based interval |
| interval_days | int | nullable — time-based interval |
| due_rule | enum | `whichever_first`, `miles_only`, `time_only` |
| last_performed_record_id | FK → MaintenanceRecord | nullable; last matching history entry |
| last_performed_date / last_performed_odometer | override fields | used if no linked record (e.g. seeded from memory) |
| active | bool | |

**Computed (not stored):** `next_due_odometer`, `next_due_date`, `status` (`ok` / `due_soon` / `overdue`) — derived at read time from interval + last performed.

**Pre-seeded templates on car creation** *(default: yes, editable/removable per car)*:

- Engine oil & filter
- Tire rotation
- Brake fluid
- Coolant
- Air filter (engine + cabin)
- State inspection / registration renewal (time-only)

**"Due soon" threshold:** Confirmed at within 500 miles or 30 days of due date (not user-configurable in Phase 1).

**Auto-linking:** Confirmed — saving a `MaintenanceRecord` auto-matches and updates the corresponding schedule's "last performed" by `asset_id` + `service_type`, with a manual override/link option in the UI for edge cases (e.g. mismatched service type naming).

### 4.6 Extensibility note (for future asset types)

`Asset.type` and the car-specific detail fields are the only car-specific parts of the schema. `MaintenanceRecord` and `MaintenanceSchedule` reference `asset_id` generically and use `odometer` as a numeric "meter" value — future asset types (e.g. generator run-hours) can reuse the same tables by treating `odometer` as a generic meter reading, or by adding a nullable `meter_value` column if a rename is cleaner. No Phase 1 schema decision should block this.

---

## 5. Business Logic

### 5.1 Due-date calculation

For a schedule with `due_rule = whichever_first`:

```
next_due_odometer = last_performed_odometer + interval_miles   (if interval_miles set)
next_due_date     = last_performed_date + interval_days        (if interval_days set)

status = overdue   if current_odometer >= next_due_odometer OR today >= next_due_date
       = due_soon  if within threshold of either
       = ok        otherwise
```

Mileage-only or time-only schedules use just the relevant half of this logic.

### 5.2 Reporting (Phase 1)

Single report: **Total out-of-pocket cost per car**, filterable by:

- All time (default view)
- Custom date range (e.g. last 12 months, year-to-date, or arbitrary start/end) — **in scope for Phase 1**

Calculation: `SUM(total_cost) WHERE coverage_type = 'out_of_pocket' AND service_date BETWEEN :start AND :end GROUP BY asset_id`. Warranty/recall/goodwill records excluded from the total but still visible in history (transparency on what happened, just not counted as spend).

---

## 6. API Surface (high-level)

FastAPI, REST-ish, JSON. Illustrative — final route naming decided at implementation time.

```
POST   /auth/login
POST   /auth/logout
GET    /auth/me

GET    /assets
POST   /assets
GET    /assets/{id}
PATCH  /assets/{id}
DELETE /assets/{id}          (soft delete / archive)

GET    /assets/{id}/records
POST   /assets/{id}/records
PATCH  /records/{id}
DELETE /records/{id}

GET    /assets/{id}/schedules
POST   /assets/{id}/schedules
PATCH  /schedules/{id}
DELETE /schedules/{id}

GET    /dashboard                 (aggregated due/overdue across assets)
GET    /reports/spend             (out-of-pocket totals per car; optional ?start_date=&end_date=)

GET    /export/backup             (full JSON export)
POST   /import/backup             (full JSON restore)
GET    /export/csv/records        (CSV of maintenance history)
```

---

## 7. UI Screens (Phase 1)

1. **Login** — username/password
2. **Dashboard** — per-car cards (name, odometer, overdue/due-soon count); global "due soon" list; quick "Log service" action
3. **Asset (car) detail** — profile fields, current odometer, schedule list with status, history timeline
4. **Log maintenance** — form: asset, service type, date, odometer, provider, coverage type (defaults to `out_of_pocket`; switching to warranty/recall/goodwill defaults cost to `0.00`, still editable), total cost, campaign/RO # (shown only if coverage is warranty/recall/goodwill), notes
5. **Schedules** — list/edit intervals per car; mark complete (creates a linked history record)
6. **Reports** — out-of-pocket total per car; all-time view plus a date-range picker
7. **Settings** — manage users (2 fixed accounts), export backup, import backup, export CSV

**Add car form** pre-populates the template schedules from §4.5; user can edit or remove any before saving.

---

## 8. Export / Import

| Format | Purpose | Contents |
|---|---|---|
| **JSON** | Full backup & restore, environment migration | Users (minus password hashes, or re-hashed on import — decide at build time), assets, records, schedules — full fidelity |
| **CSV** | Human-readable, spreadsheet analysis | Maintenance records (one row per service event); not used for restore |

**Import behavior:** JSON import is a **full restore** (replace current data) in Phase 1 — no partial/merge import. This keeps the logic simple and matches the stated use case (disaster recovery / rehosting).

**Import safety:** Confirmed — full-replace import requires an explicit confirmation step in the UI, and the app automatically snapshots current data to a timestamped backup file immediately before an import is applied.

---

## 9. Tech Stack

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI |
| Database | SQLite (single file, easy to back up by copying) |
| ORM | SQLAlchemy (or SQLModel, pairs well with FastAPI + Pydantic) — decide at kickoff |
| Auth | Session-based login (e.g. signed cookie) — simplest for 2 local users; no OAuth needed |
| Frontend | React SPA, calling the FastAPI backend as a JSON API |
| Hosting (Phase 1) | Local process (`uvicorn` for the API; SPA served as a static build or via a lightweight dev server), accessed via `localhost` or LAN IP |

**Frontend decision:** React SPA. Chosen for a nicer dashboard UX and because it carries forward more directly toward a future mobile-friendly / iOS-facing web view. The FastAPI backend is a pure JSON API with no server-rendered pages, keeping a clean API/UI boundary for later cloud hosting.

**Platform scope:** Confirmed OS-agnostic Python setup (works on macOS now; portable to Linux/cloud later), no macOS-specific tooling or paths.

---

## 10. Non-Functional Requirements

- **Data durability:** SQLite file + regular manual JSON export is the backup strategy in Phase 1 (no automated scheduled backups yet).
- **Performance:** Trivial at this scale (2 users, 2 assets, hundreds of records) — no special requirements.
- **Security:** Local network only in Phase 1; password hashing required even though exposure is minimal, since this establishes the pattern for later cloud deployment.
- **Portability:** No hard-coded local paths in a way that blocks moving the SQLite file or redeploying the API elsewhere later.

---

## 11. Decisions Log

All Phase 1 open items have been resolved:

1. **Cars:** 2015 Honda Pilot; 2026 Honda CR-V Hybrid
2. **Second user:** Brandy Valentine; full sharing, no per-car ownership distinction
3. **Remote access:** Home network only for Phase 1
4. **Units:** Miles / USD
5. **Due-soon threshold:** 500 miles or 30 days before due
6. **Auto-linking:** Service records auto-match to schedules by asset + service type, with manual override
7. **Spend report:** All-time view **plus** custom date-range filtering, in scope for Phase 1
8. **Import safety:** Confirmation step required + automatic pre-import backup snapshot
9. **Frontend:** React SPA (not server-rendered)
10. **Platform scope:** OS-agnostic Python setup

---

## 12. Future Phases (not Phase 1, noted for context)

- Additional asset types (bicycle, generator, AC, garage door, 3D printer, coffee equipment)
- iOS app (native or hybrid) / mobile-friendly remote access
- Cloud hosting for remote access
- Recall lookup API (NHTSA) integration
- Notifications (email/push) beyond dashboard badges
- Receipt/photo attachments
- Cost breakdown (parts/labor/tax)
- Partial/merge CSV import per asset

---

*Seed this document into the implementation chat/session as the authoritative spec. Any deviation during implementation should be reflected back into this file.*
