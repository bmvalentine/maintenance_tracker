# Maintenance Tracker — Phase 2 Specification

**Status:** Finalized structure, ready for implementation kickoff — the exact per-type field lists and schedule intervals (§3, §5) are still draft defaults to sanity-check against your actual equipment during implementation, the same way Phase 1's car templates were refined
**Last updated:** 2026-07-30

This document specifies Phase 2: extending Maintenance Tracker beyond cars to the other maintainable things named in the original vision (§1 of [`PHASE-1-SPEC.md`](PHASE-1-SPEC.md)) — bicycle, backup generator, kitchen appliances, household AC units, garage door, 3D printer, and coffee equipment (grinder + machine).

Phase 1 deliberately generalized the schema for exactly this moment (§4.6, §4.7 of the Phase 1 spec): meter tracking is already unit-agnostic (`meter_reading` / `interval_meter` + `Asset.meter_unit`), service types are already a shared lookup table, and due-date/status logic already works for any meter-or-calendar combination. Phase 2 is primarily about *using* that extensibility, not rebuilding it.

---

## 1. Goal

Add support for creating assets of the following types, each with type-appropriate detail fields, meter tracking where it makes sense, and sensible default maintenance schedules — without another schema migration being needed for the *next* asset type after these.

| Type | Covers |
|---|---|
| Bicycle | Your bike(s) |
| Generator | Backup generator |
| AC unit | Household AC unit(s) |
| Garage door | Garage door + opener |
| 3D printer | Your 3D printer |
| Appliance (generic) | Kitchen appliances, coffee grinder, coffee machine, and anything else that doesn't need dedicated fields |

**Why "Appliance" is a catch-all rather than a type per item:** a fridge, a dishwasher, a hand-cranked coffee grinder, and a coffee machine have wildly different specifics, but none of them need dedicated structured fields the way a car's VIN or a generator's fuel type do — a name, brand/model, and notes cover all of them. One generic type keeps the enum from growing by one every time you buy a new kitchen gadget. If a specific item in this bucket later turns out to need real structured fields (e.g. tracking descale cycles on the coffee machine), it can graduate to its own dedicated type the same way `car` already works, without touching anything else.

---

## 2. Scope

### 2.1 In scope for Phase 2

- Six new asset types (table above), each creatable through the UI
- `MeterUnit` gains `hours` and `cycles` alongside the existing `miles`; calendar-only assets keep `meter_unit = NULL` (already supported)
- A dedicated detail sub-table per type that has genuinely distinct fields (bicycle, generator, AC unit, garage door, 3D printer), following the `car_details` pattern (§4.3 of Phase 1)
- A single generic `appliance_details` table for the catch-all type
- New global `ServiceType` entries and per-type default schedule templates (§5 below), seeded on asset creation the same way car templates are today
- Generalized "Add asset" / "Edit asset" UI: pick a type, then fill in that type's fields — replacing the car-only `AddCarScreen` / `EditCarScreen`
- Dashboard grouping/filtering by asset type
- The first real UI path for an asset with **no meter at all** (AC unit, garage door, appliance) — Phase 1 never exercised this because every car has an odometer

### 2.2 Explicitly out of scope for Phase 2

Unchanged from Phase 1's future-phases list (§12) — still not addressed here:

- iOS app / mobile-friendly remote access
- Cloud hosting / access away from home network
- Recall lookup API integration
- Notifications (email/push) beyond dashboard badges
- Receipt/photo attachments
- Cost breakdown (parts/labor/tax) — still total-cost-only
- Partial/merge import

Also out of scope for Phase 2 specifically:

- Garage-door cycle *counting* — see §3 note on `cycles`
- Per-appliance sub-types (e.g. a dedicated `coffee_machine` type) — start in the generic `appliance` bucket; revisit only if a specific item's needs outgrow it

---

## 3. Asset types, meter units, and detail fields

| Type | `AssetType` value | Meter unit | Detail table | Fields (all nullable / optional unless noted) |
|---|---|---|---|---|
| Bicycle | `bicycle` | `miles` | `bicycle_details` | brand, model, purchase_date |
| Generator | `generator` | `hours` | `generator_details` | brand, model, fuel_type (enum: gasoline / propane / diesel / natural_gas / other), wattage_rating, purchase_date |
| AC unit | `ac_unit` | none | `ac_unit_details` | brand, model, location (free text, e.g. "Upstairs"), install_date, filter_size |
| Garage door | `garage_door` | none | `garage_door_details` | opener_brand, install_date, spring_type |
| 3D printer | `printer_3d` | `hours` | `printer_3d_details` | brand, model, purchase_date |
| Appliance | `appliance` | none | `appliance_details` | brand, model, purchase_date |

**On `cycles`:** you approved adding `hours` and `cycles` as meter units, and garage doors are the obvious cycle-tracked asset — but almost nobody knows their garage door's exact cycle count without a smart opener that reports it. Rather than build a UI for a number you don't have, Phase 2 ships `garage_door` as calendar-only (`meter_unit = NULL`) and adds the `cycles` enum value now, unused, so the column/constraint already exists. **Confirmed:** add it now rather than waiting for a real use case, matching how Phase 1 laid similar groundwork early (e.g. the `coverage_type` enum design). If you get a smart opener that reports cycle counts later, wiring it up to `Asset.current_meter_reading` is additive — no migration needed.

**On bicycle using `miles` (not a new unit):** reuses the existing enum value — no schema change needed there, just a new `AssetType`.

---

## 4. Data model changes

### 4.1 Enum additions

```python
class AssetType(StrEnum):
    car = "car"
    bicycle = "bicycle"
    generator = "generator"
    ac_unit = "ac_unit"
    garage_door = "garage_door"
    printer_3d = "printer_3d"
    appliance = "appliance"

class MeterUnit(StrEnum):
    miles = "miles"
    hours = "hours"
    cycles = "cycles"
```

Both enums are stored as `String(32)` with a `CHECK` constraint (`native_enum=False`, per `app/models/base.py`), not a native SQL enum — extending them is a constraint change, not a column-type change. All new values fit comfortably inside the existing `length=32`.

### 4.2 New detail tables

Each new table follows the exact `car_details` shape: `asset_id` is both primary key and FK to `assets.id` with `ondelete="CASCADE"`, one row per asset, 1:1 relationship.

```python
class BicycleDetails(Base):
    __tablename__ = "bicycle_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    purchase_date: Mapped[date | None]

class GeneratorDetails(Base):
    __tablename__ = "generator_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    fuel_type: Mapped[FuelType | None]
    wattage_rating: Mapped[int | None]
    purchase_date: Mapped[date | None]

class AcUnitDetails(Base):
    __tablename__ = "ac_unit_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    location: Mapped[str | None] = mapped_column(String(60))
    install_date: Mapped[date | None]
    filter_size: Mapped[str | None] = mapped_column(String(30))

class GarageDoorDetails(Base):
    __tablename__ = "garage_door_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    opener_brand: Mapped[str | None] = mapped_column(String(60))
    install_date: Mapped[date | None]
    spring_type: Mapped[str | None] = mapped_column(String(60))

class Printer3dDetails(Base):
    __tablename__ = "printer_3d_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    purchase_date: Mapped[date | None]

class ApplianceDetails(Base):
    __tablename__ = "appliance_details"
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    purchase_date: Mapped[date | None]
```

`GeneratorDetails.fuel_type` introduces one new small enum (`FuelType`), not shared with anything else. All other new fields are plain strings/dates — no new enum needed for them.

`Asset` gains six new nullable 1:1 relationships (`bicycle_details`, `generator_details`, `ac_unit_details`, `garage_door_details`, `printer_3d_details`, `appliance_details`), mirroring `car_details` exactly, each with `cascade="all, delete-orphan"`, `uselist=False`, `lazy="joined"`.

**Note:** `ApplianceDetails`, `Printer3dDetails`, and `BicycleDetails` end up with identical shapes (brand/model/purchase_date). **Confirmed:** kept as separate tables rather than collapsed into one, preserving the "each asset type owns its own detail table" pattern §4.3 established. Collapsing them would mean the code has to special-case "well, these three types actually share a table" the first time a fourth brand/model-only type shows up — consistency won out over deduplication here.

### 4.3 No changes needed to `Asset`, `MaintenanceRecord`, or `MaintenanceSchedule`

This is the payoff of §4.6/§4.7 from Phase 1: the meter fields, the service-type FK, the due-date computation, and the auto-linking logic are all already asset-type-agnostic. Phase 2 adds rows and tables; it doesn't touch the shape of the tables Phase 1 already generalized.

---

## 5. Service types & schedule templates

New global `ServiceType` entries (shared vocabulary, same table as car service types — some are reusable across types, e.g. `filter_replacement` applies to both AC units and appliances with filters):

| Key | Label |
|---|---|
| `chain_lubrication` | Chain Lubrication |
| `brake_pad_inspection` | Brake Pad Inspection |
| `tires_replaced` *(already exists)* | Tires Replaced |
| `generator_oil_change` | Generator Oil Change |
| `spark_plug` *(already exists as `spark_plugs`)* | reuse existing |
| `load_test` | Monthly Load Test / Exercise Run |
| `filter_replacement` | Filter Replacement |
| `coil_cleaning` | Coil Cleaning |
| `professional_service` | Professional Service Checkup |
| `lubrication` | Lubrication |
| `safety_sensor_test` | Safety Sensor Test |
| `spring_inspection` | Spring Inspection |
| `nozzle_cleaning` | Nozzle Cleaning / Replacement |
| `bed_releveling` | Bed Releveling |
| `belt_tension_check` | Belt Tension Check |
| `descaling` | Descaling |
| `deep_cleaning` | Deep Cleaning |

Default schedule templates per type (same table shape as `CAR_SCHEDULE_TEMPLATES` in `app/seed.py`), all editable/removable per asset at creation time like cars today:

| Type | Service type | Interval (meter) | Interval (days) | Due rule |
|---|---|---|---|---|
| Bicycle | Chain Lubrication | 200 mi | 30 | whichever_first |
| Bicycle | Brake Pad Inspection | 500 mi | — | meter_only |
| Bicycle | Tires Replaced | 2,000 mi | — | meter_only |
| Generator | Generator Oil Change | 100 hrs | 365 | whichever_first |
| Generator | Air Filter | 200 hrs | — | meter_only |
| Generator | Spark Plug | 100 hrs | — | meter_only |
| Generator | Monthly Load Test / Exercise Run | — | 30 | time_only |
| AC unit | Filter Replacement | — | 90 | time_only |
| AC unit | Coil Cleaning | — | 365 | time_only |
| AC unit | Professional Service Checkup | — | 365 | time_only |
| Garage door | Lubrication | — | 180 | time_only |
| Garage door | Safety Sensor Test | — | 180 | time_only |
| Garage door | Spring Inspection | — | 365 | time_only |
| 3D printer | Nozzle Cleaning / Replacement | 50 hrs | — | meter_only |
| 3D printer | Bed Releveling | 25 hrs | — | meter_only |
| 3D printer | Belt Tension Check | — | 180 | time_only |
| Appliance | *(none)* | — | — | — |

**Appliance gets no default templates**, as the one deliberate exception to "seed defaults for every type." A fridge, a dishwasher, and a hand-cranked coffee grinder have nothing sensible in common to pre-fill; you add schedules manually per item (e.g. "Descaling" every 90 days for the coffee machine, "Deep Cleaning" annually for the fridge coils). The `descaling` and `deep_cleaning` service types above exist so those are one click away, not free text.

All specific intervals in the table are my working defaults based on typical manufacturer guidance, not verified against your actual equipment — **treat every number in this table as a draft to edit**, the same way the car templates were before you reviewed them.

---

## 6. Business logic

No changes to the due-date/status algorithm (§5.1 of Phase 1) — it already handles meter-only, time-only, whichever-first, and no-meter-at-all cases via the `unknown` status. What Phase 2 actually exercises for the first time:

- **An asset with `meter_unit = NULL` and schedules that are all `time_only`.** This already works per the Phase 1 due-rule design, but Phase 1 never had a real asset to prove it against — every car has an odometer. AC units, garage doors, and appliances are the first assets where this path runs live. Worth a specific test pass here, not just trusting the Phase 1 test suite's car-shaped fixtures.
- **Dashboard status roll-up across mixed meter/no-meter assets.** The per-asset status logic doesn't change, but the dashboard's "worst asset first" ordering (§6 of Phase 1) needs to keep working sensibly when some assets have no meter dimension to consider at all.

---

## 7. API changes

Mostly additive, following the existing route conventions (§6 of Phase 1):

```
GET  /asset-types                     (NEW — metadata for the frontend: label, icon key,
                                        has_meter, default meter_unit, detail field schema
                                        per type)
```

**Why a new endpoint:** with one asset type (`car`), the frontend could hardcode the "Add asset" form. With seven, hardcoding a switch statement per type in the frontend means every new type change requires a frontend deploy in two places (the type-specific fields component *and* wherever the type list/picker lives). A single metadata endpoint lets the "pick a type" screen and the dynamic field renderer both stay data-driven. **Confirmed:** build this now rather than hardcoding per-type components, since it scales better past these seven types.

Existing endpoints already generalized in Phase 1 and requiring no signature changes:

```
GET  /schedule-templates?asset_type=  (already parameterized by asset_type — §6 Phase 1)
POST /assets                          (already accepts any AssetType — needs new Pydantic
                                        schemas for the new detail payloads, not a route change)
```

`POST /assets` and `PATCH /assets/{id}` need their request/response schemas extended with a discriminated union over the new detail payloads (mirroring how `car_details` is nested in the existing asset schema today).

---

## 8. UI changes

- **`AddCarScreen` / `EditCarScreen` → `AddAssetScreen` / `EditAssetScreen`.** New first step: a type picker (icon + label grid, driven by `GET /asset-types`). Selecting a type reveals that type's fields.
- **`CarFields` → per-type field components**, driven by the `detail field schema` from `GET /asset-types` (consistent with §4.2's decision to keep separate tables, and §7's decision to make the type picker data-driven).
- **`AssetDetailScreen`** needs to render whichever detail table applies, and — new for Phase 2 — gracefully render a car-detail-style screen for an asset with **no meter card at all** (AC unit, garage door, appliance) rather than showing an empty/zero odometer.
- **Dashboard grouping/filtering by type**, per your answer: filter chips or a type dropdown, sorted by status within each group the same way cars are sorted today.
- **Icons per type**: `frontend/public/icons.svg` needs new icons for bicycle, generator, AC unit, garage door, 3D printer, and appliance (a generic "wrench" or "appliance" glyph is fine for the catch-all). **Confirmed:** the implementation chat will pick simple line icons consistent with the existing sprite rather than sourcing a specific set.

---

## 9. Export / import & CSV

- **JSON backup/restore**: extend the transfer service to include the six new detail tables, following the exact pattern already used for `car_details`. No format change, just more tables covered.
- **CSV export**: the current maintenance-history CSV hardcodes an `Odometer (mi)` column header (§8 "Field naming in exports" of Phase 1). With multiple meter units in play, this needs to become unit-aware — e.g. show the record's actual unit (`Odometer (mi)`, `Hours`, or blank for calendar-only) rather than assuming miles for every row. This is a small but necessary generalization, not previously needed with cars-only data.

---

## 10. Migration plan (Alembic)

1. Widen the `CHECK` constraints backing `AssetType` and `MeterUnit` (SQLite requires the batch-mode table rewrite already established in `app/models/base.py`'s naming convention comment — same mechanism as any future enum change).
2. Create the six new detail tables (`bicycle_details`, `generator_details`, `ac_unit_details`, `garage_door_details`, `printer_3d_details`, `appliance_details`), each with a `CASCADE` FK to `assets.id`.
3. Add the small new `FuelType` enum (used only by `generator_details.fuel_type`).
4. No data migration needed for existing rows — every current asset is `type = car` and keeps its existing `car_details` row untouched.
5. Extend `app/seed.py`: new `BuiltinServiceType` entries (§5 above) and a `SCHEDULE_TEMPLATES_BY_ASSET_TYPE` entry per new type (empty tuple for `appliance`).

---

## 11. Decisions log

Confirmed for Phase 2:

1. **Scope:** all six remaining asset types from the original vision, in one pass
2. **New meter units:** `hours` and `cycles` added to `MeterUnit`; `cycles` is added to the enum now, unused, matching how Phase 1 laid similar groundwork early (garage door ships calendar-only — see §3)
3. **Coverage tracking:** identical `coverage_type` model applies to every asset type, unchanged from Phase 1
4. **Dashboard:** grouped/filterable by asset type
5. **Schedule templates:** seeded by default for every new type **except** `appliance`, which is too heterogeneous for one-size-fits-all defaults (§5)
6. **Appliance type:** kitchen appliances, coffee grinder, and coffee machine all share one generic `appliance` type rather than each getting a dedicated type (§1)
7. **Detail tables:** kept as separate per-type tables even where shapes are identical (bicycle / 3D printer / appliance), for consistency with the established `car_details` pattern (§4.2)
8. **Frontend architecture:** a data-driven `GET /asset-types` metadata endpoint drives the type picker and dynamic field rendering, rather than hardcoded per-type components (§7, §8)
9. **Icons:** the implementation chat will pick simple line icons consistent with the existing sprite (§8)

---

## 12. Open items — please confirm or edit before implementation

1. **Field lists per type** (§3, §4.2) — brand/model/purchase_date etc. are my draft guesses at what's worth capturing per type. Add, remove, or adjust before this becomes the schema.
2. **Schedule intervals** (§5 table) — same caveat as the original car templates: manufacturer-guidance defaults, not tailored to your specific generator/printer/etc. Worth a real look before they become what "overdue" means.

---

## 13. Future phases (still deferred, unchanged from Phase 1 §12)

- iOS app / mobile-friendly remote access
- Cloud hosting for remote access
- Recall lookup API (NHTSA) integration
- Notifications (email/push) beyond dashboard badges
- Receipt/photo attachments
- Cost breakdown (parts/labor/tax)
- Partial/merge import
- Per-appliance dedicated types, if a specific item's tracking needs outgrow the generic bucket

---

*Seed this document (alongside `PHASE-1-SPEC.md`) into the implementation chat/session once the open items in §12 are resolved. Any deviation during implementation should be reflected back into this file, the way Phase 1 implementation logged its own decisions in §11 of that document.*
