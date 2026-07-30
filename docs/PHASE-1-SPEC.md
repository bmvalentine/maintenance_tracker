# Maintenance Tracker — Phase 1 Specification

**Status:** Implemented — every screen and endpoint below is built and tested
**Last updated:** 2026-07-30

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
- Meter tracking — odometer for cars (updated via service records or standalone update)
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
| current_meter_reading | int | nullable; generic meter value — odometer miles for a car, run-hours for a future generator. Updated by service records or manually |
| meter_unit | enum | nullable; `miles` in Phase 1. `NULL` means the asset has no meter at all (e.g. a purely time-serviced appliance) |
| created_at / updated_at | datetime | |

`current_meter_reading` and `meter_unit` live on `Asset` rather than in the car sub-table because the dashboard and every due-date computation need them for *any* asset type. Keeping them generic here is what makes §4.6 work.

Car-specific fields are stored in a dedicated `car_details` sub-table keyed 1:1 by `asset_id`. Future asset types add their own sibling detail tables rather than accumulating nullable columns on `Asset`:

| Field | Type | Notes |
|---|---|---|
| year | int | |
| make | string | |
| model | string | |
| vin | string | optional, unique if provided |
| license_plate | string | optional |
| purchase_date | date | optional |
| purchase_odometer | int | optional, baseline. Deliberately keeps car vocabulary — it lives in the car-specific table |

**Seed data (Phase 1 cars):**

| | Year | Make | Model |
|---|---|---|---|
| Car 1 | 2015 | Honda | Pilot |
| Car 2 | 2026 | Honda | CR-V Hybrid |

VIN, license plate, current odometer, and purchase details to be entered by the user through the "Add car" UI rather than hard-coded — the table above is for planning/seeding context only.

**Units:** Miles and USD. Confirmed for Phase 1 — no unit-switching UI. `Asset.meter_unit` is set to `miles` when a car is created and is never exposed for editing; it exists so that a later asset type measured in something other than miles doesn't require a schema migration.

### 4.4 `MaintenanceRecord` (history)

| Field | Type | Notes |
|---|---|---|
| id | int/UUID | primary key |
| asset_id | FK → Asset | |
| service_date | date | required |
| meter_reading | int | required for cars (odometer miles); raises `Asset.current_meter_reading` if higher than the current value, never lowers it |
| service_type_id | FK → ServiceType | oil change, tire rotation, brake service, inspection, etc. — see §4.7 |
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
| service_type_id | FK → ServiceType | same vocabulary as `MaintenanceRecord` (§4.7) |
| interval_meter | int | nullable — meter-based interval (miles, for cars) |
| interval_days | int | nullable — time-based interval |
| due_rule | enum | `whichever_first`, `meter_only`, `time_only` |
| last_performed_record_id | FK → MaintenanceRecord | nullable; last matching history entry |
| last_performed_date / last_performed_meter_reading | override fields | used if no linked record (e.g. seeded from memory) |
| manual_link | bool | true when the link above was pinned by hand rather than derived by auto-linking |
| active | bool | |

A linked record supersedes the two override fields entirely rather than being merged with them, so "last performed" always comes from one coherent source.

**Computed (not stored):** `next_due_meter_reading`, `next_due_date`, `status` (`ok` / `due_soon` / `overdue` / `unknown`) — derived at read time from interval + last performed.

`unknown` was added during implementation. A schedule seeded on car creation has no linked record and no override values, so there is nothing to compute a due point from. Reporting it as `ok` would hide it, and `overdue` or `due_soon` would invent urgency from missing data. `unknown` renders as a neutral "needs baseline" prompt to enter a last-performed date/reading or log the first service.

For a `whichever_first` schedule where only one half can be evaluated — say a date baseline exists but no meter baseline — a definite `overdue` or `due_soon` from the half that *is* known is still reported, since the missing half could only make things worse. But `ok` is withheld until every half the rule uses has actually been checked; otherwise a missing baseline would read as reassurance. That case reports `unknown`.

**Pre-seeded templates on car creation** *(default: yes, editable/removable per car)*:

| Template | interval_meter | interval_days | due_rule |
|---|---|---|---|
| Engine oil & filter | 7,500 | 365 | whichever_first |
| Tire rotation | 7,500 | — | meter_only |
| Brake fluid | — | 1,095 (3y) | time_only |
| Coolant | 100,000 | 3,650 (10y) | whichever_first |
| Engine air filter | 30,000 | 1,095 (3y) | whichever_first |
| Cabin air filter | 15,000 | 365 | whichever_first |
| State inspection / registration renewal | — | 365 | time_only |

Seven templates, not the six listed originally: "Air filter (engine + cabin)" is split into separate engine and cabin entries because their intervals differ by 2x and combining them would force one of the two to be wrong. Every value here is a starting default and is editable or removable per car at creation time.

**"Due soon" threshold:** Confirmed at within 500 meter units (miles, for cars) or 30 days of due date (not user-configurable in Phase 1).

**Auto-linking:** Confirmed — saving a `MaintenanceRecord` auto-matches and updates the corresponding schedule's "last performed" by `asset_id` + `service_type_id`, with a manual override/link option in the UI for edge cases. A partial unique index on (`asset_id`, `service_type_id`) `WHERE active` guarantees at most one candidate schedule per record, so the match never has a tie to break.

Rather than patching the link on each event, auto-linking recomputes it from scratch: find the newest record for this asset and service type, and point at it (or at nothing). Record creation, editing, service-type changes, deletion, and adding a schedule to a car that already has history all reduce to that one operation.

The `manual_link` flag is what lets both halves of this decision coexist. Recomputation alone would erase a hand-picked link the moment any matching record was saved; never recomputing would leave stale links behind when a record's service type changed. So auto-linking skips schedules flagged `manual_link`, and pinning a record by hand sets the flag. Clearing the link (`last_performed_record_id: null`) unsets it and immediately re-derives the automatic answer.

### 4.6 Extensibility note (for future asset types)

`Asset.type` and the `car_details` sub-table are the only car-specific parts of the schema. `MaintenanceRecord` and `MaintenanceSchedule` reference `asset_id` generically and use `meter_reading` / `interval_meter` as unit-agnostic numeric values, with `Asset.meter_unit` naming the unit they are expressed in.

A future generator tracked in run-hours, or a 3D printer tracked in print-hours, reuses these tables unchanged: it needs only a new `AssetType` value, a new `MeterUnit` value, and its own detail sub-table. Assets serviced purely on a time basis, with no meter at all, leave `current_meter_reading` and `meter_unit` NULL.

This generic naming was adopted during Phase 1 implementation rather than deferred, since renaming later would have meant coordinating changes across the schema, the API, the frontend types, and the backup format at once.

### 4.7 `ServiceType`

§4.4 originally described `service_type` as an "enum/string, user-extensible list" and §4.5 as a plain string. Implemented instead as a lookup table referenced by FK from both `MaintenanceRecord` and `MaintenanceSchedule`.

| Field | Type | Notes |
|---|---|---|
| id | int | primary key |
| key | string | unique slug, e.g. `engine_oil_and_filter` |
| label | string | display text, e.g. "Engine Oil & Filter" |
| is_builtin | bool | seeded by the app vs added by a user |
| active | bool | soft-hide from pickers without breaking history |
| sort_order | int | display ordering |

**Why a table rather than a string:** the §4.5 auto-linking rule matches a saved record to a schedule on `asset_id` + service type. With a free string that match depends on spelling, casing, and whitespace agreeing exactly; with an FK it is integer equality. It also makes "user-extensible" a real feature — a user-added type is a row, editable and renamable — rather than uncontrolled free text.

The design rule in §4.4 is unchanged: service type (what was done) and coverage type (who paid) remain independent.

---

## 5. Business Logic

### 5.1 Due-date calculation

For a schedule with `due_rule = whichever_first`:

```
next_due_meter_reading = last_performed_meter_reading + interval_meter  (if interval_meter set)
next_due_date          = last_performed_date + interval_days            (if interval_days set)

status = overdue   if current_meter_reading >= next_due_meter_reading OR today >= next_due_date
       = due_soon  if within threshold of either
       = ok        otherwise
```

Meter-only or time-only schedules use just the relevant half of this logic.

Thresholds are configurable (`MT_DUE_SOON_METER_THRESHOLD`, default 500; `MT_DUE_SOON_DAY_THRESHOLD`, default 30) and both boundaries are inclusive: exactly 500 miles or exactly 30 days out reads as `due_soon`, and exactly at the due point reads as `overdue`. When a half cannot be evaluated — no baseline, or an asset with no current meter reading — see the `unknown` rules in §4.5.

All three values are computed at read time from the current state and are never stored, so a schedule cannot drift out of date with the records behind it.

### 5.2 Reporting (Phase 1)

Single report: **Total out-of-pocket cost per car**, filterable by:

- All time (default view)
- Custom date range (e.g. last 12 months, year-to-date, or arbitrary start/end) — **in scope for Phase 1**

Calculation: `SUM(total_cost) WHERE coverage_type = 'out_of_pocket' AND service_date BETWEEN :start AND :end GROUP BY asset_id`. Warranty/recall/goodwill records excluded from the total but still visible in history (transparency on what happened, just not counted as spend).

---

## 6. API Surface (high-level)

FastAPI, REST-ish, JSON. Illustrative — final route naming decided at implementation time.

**Conventions settled at implementation time:** all routes are served under an `/api` prefix, so the SPA can be served from the same origin without path collisions. All timestamps are serialized as UTC with an explicit `Z` suffix; SQLite stores no offset, and naive timestamps would be read as local time by the browser.

```
POST   /auth/login
POST   /auth/logout
GET    /auth/me

GET    /assets
POST   /assets
GET    /assets/{id}
PATCH  /assets/{id}
DELETE /assets/{id}          (soft delete / archive)
POST   /assets/{id}/meter-reading (standalone meter update, no service record)

GET    /service-types             (vocabulary for pickers; ?include_inactive=)
POST   /service-types             (user-added type; key is normalized to a slug)
PATCH  /service-types/{id}        (label / active / sort_order; key is immutable)
GET    /schedule-templates        (defaults to prefill the Add-car form; ?asset_type=)

GET    /assets/{id}/records       (?service_type_id=&coverage_type=&start_date=&end_date=&limit=&offset=)
POST   /assets/{id}/records
GET    /records/{id}
PATCH  /records/{id}
DELETE /records/{id}

GET    /assets/{id}/schedules     (?include_inactive=)
POST   /assets/{id}/schedules
GET    /schedules/{id}
PATCH  /schedules/{id}
DELETE /schedules/{id}            (soft delete / deactivate)
POST   /schedules/{id}/complete   (mark done; creates a linked history record)

GET    /dashboard                 (aggregated due/overdue across assets)
                                  per car: overall status, status counts, and the
                                  schedules needing attention, worst car first
GET    /reports/spend             (out-of-pocket totals per car; optional ?start_date=&end_date=)
                                  grand total plus per-car totals and record counts,
                                  biggest spender first

GET    /auth/users                (the accounts sharing this install)

GET    /export/backup             (full JSON export)
POST   /import/backup             (full JSON restore; snapshots first, then clears
                                  the caller's session)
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
| **JSON** | Full backup & restore, environment migration | Users **including** password hashes, assets, car details, service types, records, schedules — full fidelity |
| **CSV** | Human-readable, spreadsheet analysis | Maintenance records (one row per service event); not used for restore |

**Password hashes in the backup:** Resolved — included. A restore is meant to be a genuine disaster-recovery restore, and excluding hashes would leave both users locked out until someone ran a CLI reset. The hashes are argon2 and the file never leaves the local machine. This does mean a backup file is sensitive and should be treated like the database itself.

**Field naming in exports:** The JSON backup uses the real schema field names (`current_meter_reading`, `meter_reading`, `interval_meter`) since it is machine-facing and round-trips through import. CSV is human-facing and uses friendly column headers instead — a car's meter column is labeled `Odometer (mi)`.

**Import behavior:** JSON import is a **full restore** (replace current data) in Phase 1 — no partial/merge import. This keeps the logic simple and matches the stated use case (disaster recovery / rehosting).

**Import safety:** Confirmed — full-replace import requires an explicit confirmation step in the UI, and the app automatically snapshots current data to a timestamped backup file immediately before an import is applied.

---

## 9. Tech Stack

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI |
| Database | SQLite (single file, easy to back up by copying) |
| ORM | SQLAlchemy 2.0 (declarative, `Mapped[]` style) with separate Pydantic v2 schemas — resolved at kickoff |
| Migrations | Alembic, from the first commit |
| Auth | Session-based login (signed cookie via Starlette `SessionMiddleware`); password hashing with `argon2-cffi` |
| Frontend | React SPA (Vite + TypeScript, CSS modules), calling the FastAPI backend as a JSON API |
| Hosting (Phase 1) | Local process (`uvicorn` for the API; SPA served as a static build or via a lightweight dev server), accessed via `localhost` or LAN IP |

**Frontend decision:** React SPA. Chosen for a nicer dashboard UX and because it carries forward more directly toward a future mobile-friendly / iOS-facing web view. The FastAPI backend is a pure JSON API with no server-rendered pages, keeping a clean API/UI boundary for later cloud hosting.

**ORM decision:** SQLAlchemy 2.0 over SQLModel. SQLModel's single-class-for-table-and-schema model works against two things Phase 1 needs a lot of: read responses carrying computed fields that don't exist as columns (`next_due_meter_reading`, `status`), and PATCH bodies where every field is optional but the column isn't nullable. Separate Pydantic v2 schemas keep those clean. SQLAlchemy 2.0 also has settled Python 3.14 support.

**Password hashing:** `argon2-cffi` directly, not `passlib`. Python 3.13 removed the stdlib `crypt` module that `passlib` imports, so it is not usable on the 3.14 runtime this targets.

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

Added during implementation kickoff (2026-07-29):

11. **Meter naming:** Odometer-specific field names generalized to meter vocabulary — `Asset.current_meter_reading`, `MaintenanceRecord.meter_reading`, `MaintenanceSchedule.interval_meter` and `last_performed_meter_reading`, computed `next_due_meter_reading`, and the `DueRule.meter_only` enum value. `CarDetails.purchase_odometer` intentionally keeps car vocabulary. UI copy (§7) and CSV headers still read "odometer" for cars.
12. **Meter unit:** `Asset.meter_unit` added as a nullable enum (`miles` only in Phase 1, no UI to change it). Free to add now; avoids a migration when a non-mile asset type arrives.
13. **Car detail storage:** §4.3 previously allowed either dedicated columns or a sub-table. Fixed on the `car_details` sub-table, so future asset types add sibling tables instead of piling nullable columns onto `Asset`.
14. **Meter roll-up rule:** A service record raises `Asset.current_meter_reading` only when its `meter_reading` is higher than the stored value; it never lowers it. This keeps a back-dated record entry from rolling the odometer backwards.
15. **ORM:** SQLAlchemy 2.0 declarative with separate Pydantic v2 schemas, plus Alembic from the first commit (§9).
16. **Service types:** Lookup table with FKs rather than an enum or free string (§4.7).
17. **Schedule status:** Fourth value `unknown` added for schedules with no baseline (§4.5).
18. **Template schedules:** Seven templates with concrete default intervals; engine and cabin air filters split into separate entries (§4.5).
19. **Backup contents:** JSON backup includes argon2 password hashes so a restore is immediately usable (§8).
20. **Frontend tooling:** Vite + React + TypeScript with CSS modules; no UI component framework (§9).
21. **Manual link flag:** `MaintenanceSchedule.manual_link` added so auto-linking and the §4.5 manual override can coexist without one overwriting the other.
22. **Partial due evaluation:** A half-evaluable `whichever_first` schedule reports a definite `overdue`/`due_soon`, but reports `unknown` rather than `ok` (§4.5).
23. **Meter is a high-water mark:** Deleting or lowering a service record does not lower `Asset.current_meter_reading`, because standalone readings have no backing record to recompute from. `POST /assets/{id}/meter-reading` with `allow_decrease: true` is the way to correct it.
24. **Unused intervals rejected:** The API rejects an `interval_meter` on a `time_only` schedule (and vice versa), which is stricter than the database CHECK. A stored-but-ignored interval would display as if it affected the due date.
25. **Service type keys are immutable:** `ServiceType.label`, `active`, and `sort_order` are editable; `key` is not, since records and schedules match on it.
26. **A car with no schedules is `ok`, not `unknown`:** on the dashboard, tracking nothing means nothing is wrong. `unknown` is reserved for a schedule that exists but lacks a baseline, which is a prompt to act.
27. **Endpoints are built alongside the screen that consumes them** rather than as a separate backend phase, so each API contract is designed once and the UI is written against the real shape.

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
