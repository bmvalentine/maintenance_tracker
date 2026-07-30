# Maintenance Tracker — User Guide

How to use the app. For installing and starting it, see
[Running Maintenance Tracker](RUNNING.md).

---

## Contents

- [What this app is for](#what-this-app-is-for)
- [The two ideas behind it](#the-two-ideas-behind-it)
- [Signing in](#signing-in)
- [Dashboard](#dashboard)
- [Car page](#car-page)
- [Adding a car](#adding-a-car)
- [Logging maintenance](#logging-maintenance)
- [Schedules](#schedules)
- [Reports](#reports)
- [Settings](#settings)
- [Common tasks](#common-tasks)
- [When something looks wrong](#when-something-looks-wrong)

---

## What this app is for

Two questions, for each of your cars:

1. **What has been done to it?** Every oil change, brake job, recall and inspection, with
   dates, mileage, who did it, and what it cost.
2. **What is due?** Based on how you drive and how much time has passed, what needs doing
   now and what is coming up.

It also answers a third, quieter question: **what is this car actually costing me?**

Everything is shared. Both accounts see the same cars and the same history; neither owns a
particular car.

---

## The two ideas behind it

Almost everything in the app follows from these two, so they are worth a minute.

### Records and schedules are different things

A **record** is something that happened: on this date, at this mileage, this was done.
Records are history and never change on their own.

A **schedule** is a rule: this should happen every so many miles or months. Schedules have
no history of their own — they look at your records to work out when the thing was last
done, and count forward from there.

So you never tell the app "the oil change is now up to date". You log the oil change, and
the schedule notices.

### What was done is separate from who paid

A recall repair is not a kind of service — it is a brake job, or a software update, that
somebody else paid for. So each record has both:

- a **Service** — what was physically done
- a **Coverage** — who paid for it

That is why there is no "Recall" option in the service list. Log the actual work, and set
Coverage to Recall. The repair stays in your history where you can see it, but it doesn't
count against what the car has cost you.

---

## Signing in

Enter your username and password. Use **Show** inside the password box to check what you
typed before submitting.

You stay signed in for two weeks unless you sign out.

If an **amber badge** appears above the form, the app is running against a scratch
database — a practice copy with its own separate accounts. Your usual password will not
work there. See [Running](RUNNING.md#experimenting-safely).

---

## Dashboard

The front page: every car, worst first.

At the top, a count of everything needing attention across all cars — how many services are
overdue, due soon, and so on.

Each car shows its name, what it is, its current odometer, an overall status, and the
specific services wanting attention. Click a car to open it. **Add a car** is top right.

Cars you have archived appear in a separate list at the bottom, and can still be opened.

### What the statuses mean

| Badge | Meaning |
|---|---|
| **Overdue** | Past due, by mileage or by date. |
| **Due soon** | Within 500 miles or 30 days of being due. |
| **OK** | Not due yet. |
| **Needs baseline** | The app cannot tell. It knows the interval but not when the thing was last done, so it has nothing to count from. |

**Needs baseline** is normal for a car you have just added, and it is deliberately not
shown as "OK" — the app is saying *I don't know*, not *you're fine*. It resolves itself the
first time you log that service, or you can fill it in directly. See
[Schedules](#schedules).

---

## Car page

Everything about one car.

- **Details** — year, make, model, plate, VIN, purchase date and mileage. **Edit** is top
  right.
- **Odometer** — the current reading, with a box to update it. See
  [Updating the odometer](#updating-the-odometer).
- **Schedules** — every rule for this car, worst first, with when each is next due. Click
  a name to edit it; **Mark done** logs it as just performed. **Add schedule** adds another.
- **History** — everything logged for this car, newest first, ten at a time, with **Show
  older** for the rest. Click any entry to edit or delete it.

In the history, costs covered by somebody else are shown struck through — the money was
spent, but not by you, so it isn't counted in your totals.

An archived car shows a banner at the top with a **Restore** action.

---

## Adding a car

**Add a car** on the dashboard.

### Fields

| Field | Required | Notes |
|---|---|---|
| **Name** | Yes | What you call it day to day — "Pilot", "Brandy's car". This is what appears everywhere else. |
| **Year**, **Make**, **Model** | Yes | 1900–2100 for the year. |
| **Current odometer** | No | Today's reading. Leave blank and add it later if you don't know it. |
| **License plate** | No | |
| **VIN** | No | Up to 17 characters. Must be unique across your cars. |
| **Purchase date** | No | |
| **Odometer at purchase** | No | Useful for knowing how much of the car's life you've owned. |
| **Notes** | No | Anything else. |

### The suggested schedules

Below the details, the form offers a set of common maintenance schedules already filled in:

| Service | Suggested interval |
|---|---|
| Engine Oil & Filter | 7,500 miles or 1 year, whichever comes first |
| Tire Rotation | 7,500 miles |
| Brake Fluid | 3 years |
| Coolant | 100,000 miles or 10 years |
| Engine Air Filter | 30,000 miles or 3 years |
| Cabin Air Filter | 15,000 miles or 1 year |
| State Inspection / Registration Renewal | 1 year |

These are starting points, not gospel — change any interval, remove any you don't want, and
add more later. Your car's own service schedule is the authority.

All of them will read **Needs baseline** until you either log the service or tell the app
when it was last done.

---

## Logging maintenance

**Log maintenance** on a car's page, or **Mark done** on a specific schedule.

### What was done

| Field | Required | Notes |
|---|---|---|
| **Service** | Yes | What was done. If you used **Mark done**, this is fixed to that schedule's service. |
| **Date** | Yes | When it was done. Cannot be in the future. Defaults to today. |
| **Odometer** | Yes | The reading at the time. Prefilled with the car's current reading. |
| **Provider** | No | The shop's name, or "DIY". |

### What it cost

| Field | Required | Notes |
|---|---|---|
| **Coverage** | Yes | Who paid. Defaults to Out of pocket. |
| **Total cost** | No | The whole cost including parts, labour and tax. Left blank, it saves as $0.00. |
| **Campaign / RO number** | No | Only appears for warranty, recall, goodwill and other. From the recall notice or repair order. |
| **Notes** | No | What was actually done, what to watch, anything worth remembering. |

### Coverage types

| Coverage | Use it when | Counted as your spend? |
|---|---|---|
| **Out of pocket** | You paid | Yes |
| **Manufacturer warranty** | Covered by warranty | No |
| **Recall** | A recall or service campaign | No |
| **Goodwill** | The dealer covered it as a gesture | No |
| **Other** | Insurance, a third party, anything else | No |

Choosing anything but Out of pocket sets the cost to `0.00` for you, since that is usually
right — but you can change it. If a warranty repair had a deductible, put the deductible
in. Only Out of pocket amounts appear in Reports.

### What happens when you save

Three things, without being asked:

1. **The car's odometer moves up** if your reading is higher than the current one. It never
   moves down — see below.
2. **A matching schedule updates.** If the car has a schedule for that service, it now
   counts from this record, and its next due date and status are recalculated.
3. **The history entry appears** on the car's page.

### Editing and deleting

Click any history entry to change it. The **Delete this record** section is at the bottom
of the edit form.

Deleting is permanent. Any schedule that was counting from that record falls back to the
next most recent matching one. The car's odometer does *not* go back down.

---

## Schedules

A schedule says how often something should be done, and the app works out when it is next
due from your history.

### Adding or editing

From a car's page: **Add schedule**, or click the name of an existing one.

#### Interval

| Field | Notes |
|---|---|
| **Service** | What the schedule is for. Cannot be changed once created — remove it and add another instead. Services already scheduled for this car aren't offered, since one schedule per service is the limit. |
| **Due by** | Mileage only, Time only, or mileage or time whichever comes first. |
| **Every** | The mileage interval, e.g. 7,500 miles. |
| **And every** | The time interval in days, e.g. 365. |

With **whichever comes first**, both are set and the nearer one wins — the usual case for
oil changes, where you want it done annually even if you barely drive.

#### Last performed

This is the baseline: the point the interval counts from. Without it the schedule reads
**Needs baseline**.

You have two ways to set it, and normally you don't set it at all:

- **Automatic (the default).** Leave it alone and log the service normally. The schedule
  follows the newest matching record by itself, forever.
- **By hand.** Fill in **Date** and **Odometer** with what you remember. Useful when
  setting up a car whose recent history predates the app — you know the oil was changed
  around 120,000 miles last spring, but you're not going to enter every past service.

When editing, a **Counts against** dropdown lets you pin one specific record. Use it only
when the automatic match gets it wrong — for instance the work was logged under a
differently named service. Pinning switches that schedule off automatic; setting it back to
"Newest matching service (automatic)" switches it back on.

### Marking one done

**Mark done** on the schedule row opens the maintenance form with the service already
chosen. Fill in the date, mileage and cost as usual. It becomes an ordinary history entry
and resets the schedule.

### Removing one

Open the schedule and use **Remove this schedule**. It stops being tracked and disappears
from the car's list and the dashboard. Your history is untouched — the services you logged
stay exactly where they are.

---

## Reports

What your cars have cost you out of pocket.

Choose a period across the top: **All time**, **Year to date**, **Last 12 months**, or
**Custom** with your own dates. Typing in either date box switches to Custom by itself.
Leaving both empty means all time.

You get the total for the period, then each car with its own total and a bar showing how
they compare. Cars with no spending in the period are still listed, at zero.

**Only out-of-pocket money is counted.** Warranty, recall, and goodwill work is excluded —
it is still in your history, but it is not what the car cost you. That is the number worth
knowing when deciding whether to keep a car.

---

## Settings

### Your profile

Your display name, which is what appears against the services you log. Your username
cannot be changed here.

### Password

Change your own password. You need your current one. Use **Show** on any box to check what
you typed.

### Accounts

Both accounts on this install. Yours is marked. Everything is shared between them.

### Database

Which set of data you are working with — `data` for your real data, or the name of a
scratch copy. See [Running](RUNNING.md#experimenting-safely).

### Export

- **Full backup (JSON)** — a complete copy for safekeeping or moving to another machine.
  It includes password hashes so a restore is immediately usable, which makes the file as
  sensitive as the app itself. Keep it somewhere sensible.
- **Service history (CSV)** — every service as a spreadsheet row, for your own analysis.
  Cannot be used to restore.

### Restore from a backup

Loads a JSON backup and **replaces everything** — this is not a merge. Choose the file,
check the summary of what it contains, then confirm.

Before anything is replaced, your current data is written to a timestamped file in
`data/backups/`, so choosing the wrong file is recoverable. You are signed out afterwards,
because the accounts have been replaced; sign in with the credentials from the backup.

---

## Common tasks

### Setting up a car you have owned for years

1. Add the car with its current mileage, keeping the suggested schedules.
2. Log the services you actually remember — the last oil change, the last set of tires.
   Approximate dates and mileages are fine and far better than nothing.
3. For anything you can't remember but know is roughly current, open that schedule and fill
   in **Last performed** by hand.
4. Anything genuinely unknown, leave as **Needs baseline**. It will sort itself out the
   first time you log that service.

Don't try to enter years of history. The app is most useful going forward.

### Recording a shop visit that did several things

Log one record per service. A visit that did an oil change, rotated the tires, and replaced
the cabin filter is three records, all on the same date and mileage.

That is more typing, but it is what lets each schedule reset independently — and each
service has its own interval. Put the invoice total on whichever line makes sense to you
and zero on the rest, or split it as it appeared on the bill.

### Recording a recall

Log what was physically done as the **Service** — brake service, software update, or
Diagnostic / Inspection if nothing else fits. Set **Coverage** to Recall and put the
campaign number in **Campaign / RO number**. Leave the cost at zero.

It shows in your history with the campaign number, and stays out of your spending totals.

### Updating the odometer

On the car's page, type the new reading into the odometer box and press **Update**. You do
not need to log a service to do this — and keeping it current is what makes "due soon" mean
anything.

**The odometer only goes up.** If you enter a lower number, the app stops and asks you to
confirm, and the button turns red. That guard exists because a mistyped reading — 218,400
instead of 128,400 — would otherwise make every mileage-based schedule wrong at once, and
you would have no way of knowing. If you really are correcting a typo, confirm and it will
accept it.

Logging a back-dated service never drags the odometer backwards either.

### Getting your data out

**Settings → Export**. CSV for a spreadsheet, JSON for a complete backup.

### Retiring a car you no longer own

Open the car, choose **Edit**, and use **Archive** at the bottom. It leaves the dashboard's
main list and stops appearing in the attention counts, but its history is kept and its past
spending still appears in Reports. Archived cars are listed at the bottom of the dashboard
and can be restored at any time.

---

## When something looks wrong

### A schedule says "Needs baseline"

It doesn't know when that service was last done, so it has nothing to count from. Either
log the service, or open the schedule and fill in **Last performed**.

### A schedule is due at the wrong time

Open it and check three things: the interval, and what **Counts against** is pointing at.
If it is pinned to a specific record, that pin may be stale — set it back to "Newest
matching service (automatic)".

If it is on automatic and still wrong, the service was probably logged under a different
service type, so the schedule can't see it. Either correct the record's service, or pin the
schedule to it.

### A service I logged didn't update its schedule

Almost always a service-type mismatch: the record says "Brake Service" and the schedule
watches "Brake Fluid". Open the record and check its Service is the same one the schedule
tracks.

### The odometer is too high and won't go down

That is the guard doing its job — see [Updating the odometer](#updating-the-odometer).
Enter the correct number, and confirm when it asks.

### A cost shows struck through in the history

That entry's coverage is warranty, recall, goodwill or other, meaning somebody else paid.
It stays visible in your history but is left out of Reports. If you actually paid, edit the
record and set Coverage to Out of pocket.

### Reports shows less than I expected

Only out-of-pocket spending is counted, and only within the selected period. Check the
period at the top is what you meant — and remember that warranty and recall work is
excluded by design.

### "Could not reach the server. Is the backend running?"

The app itself isn't running, or has stopped. See
[Troubleshooting](RUNNING.md#troubleshooting).

### I can't sign in

If there's an amber badge on the sign-in screen, you're on a practice database with
different accounts. Otherwise the password can be reset from the command line — see
[Managing accounts](RUNNING.md#managing-accounts).
