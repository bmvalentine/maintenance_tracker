# Running Maintenance Tracker

Everything needed to install, start, stop, update, and troubleshoot the app on a
machine. For how to *use* the app once it is running, see the
[User Guide](USER-GUIDE.md).

The app runs entirely on your own machine. Nothing is sent anywhere, and there is no
account to sign up for.

---

## Contents

- [What you need](#what-you-need)
- [Setting up on a new machine](#setting-up-on-a-new-machine)
- [Bringing your existing data with you](#bringing-your-existing-data-with-you)
- [Starting the app](#starting-the-app)
- [Stopping the app](#stopping-the-app)
- [Using it from your phone or another computer](#using-it-from-your-phone-or-another-computer)
- [Updating to a newer version](#updating-to-a-newer-version)
- [Managing accounts](#managing-accounts)
- [Backups](#backups)
- [Experimenting safely](#experimenting-safely)
- [Configuration reference](#configuration-reference)
- [Troubleshooting](#troubleshooting)

---

## What you need

| | |
|---|---|
| **Python** | 3.12 or newer (developed on 3.14) |
| **Node.js** | 20 or newer, which includes `npm` |
| **git** | to clone the repository |

Check what you have:

```bash
python3 --version
node --version
git --version
```

On macOS, `brew install python node git` will get all three if anything is missing.

---

## Setting up on a new machine

Six steps, once. Roughly five minutes, most of it waiting for dependencies.

### 1. Clone the repository

```bash
git clone https://github.com/bmvalentine/maintenance_tracker.git
cd maintenance_tracker
```

Everything below is run from that directory.

### 2. Create the Python environment

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e .
cd ..
```

Add the development tools too if you intend to run the tests or change the code:

```bash
cd backend && .venv/bin/python -m pip install -e ".[dev]" && cd ..
```

### 3. Create the database

```bash
cd backend
.venv/bin/alembic upgrade head
```

This creates `data/maintenance.db` at the top of the repository and builds its tables.

### 4. Add the standard service types

```bash
.venv/bin/python -m app.cli seed
```

This fills in the list of services you can log against — oil and filter, tire rotation,
brake fluid, and so on. It is safe to run again at any time; it only adds what is
missing.

### 5. Create your accounts

```bash
.venv/bin/python -m app.cli create-user barry --display-name "Barry"
.venv/bin/python -m app.cli create-user brandy --display-name "Brandy Valentine"
cd ..
```

You will be prompted for each password, twice. Passwords must be at least 8 characters.
Leaving off `--password` like this is deliberate: typing it inline would leave it sitting
in your shell history.

Both accounts see and can edit everything. There is no owner-per-car concept.

### 6. Start it

```bash
./scripts/serve.sh
```

The first run installs the frontend dependencies and builds the app, so it takes a minute
or two. Afterwards it is quick. When it finishes, open **http://127.0.0.1:8000** and sign
in.

---

## Bringing your existing data with you

If you already use the app on another machine, do one of these *after* step 4 above.
Pick whichever suits — the first is simpler, the second is tidier.

### Option A — copy the data folder

On the old machine, stop the app. Then copy the whole `data/` directory across, replacing
the new machine's copy:

```bash
# on the old machine
cp -R data ~/Desktop/maintenance-data

# then, on the new machine, from the repository root
rm -rf data && cp -R ~/Desktop/maintenance-data data
```

That moves the database, your accounts and passwords, and every past backup snapshot in
one go. You can skip step 5 entirely: your existing accounts come with it. Run
`cd backend && .venv/bin/alembic upgrade head` afterwards in case the new version expects
a newer schema.

### Option B — export and restore a backup file

1. On the **old** machine, sign in, go to **Settings → Export → Full backup (JSON)**, and
   click Download. Copy that file to the new machine.
2. On the **new** machine, complete step 5 above to create a temporary account, then start
   the app and sign in with it.
3. Go to **Settings → Restore from a backup**, choose the file, and confirm.

You will be signed out immediately afterwards. That is expected: the restore replaced the
account list with the old machine's accounts, so **sign back in with your old machine's
username and password**. The temporary account from step 5 no longer exists.

> The backup file contains password hashes, which is what makes this work. Treat the file
> as you would the database itself.

---

## Starting the app

There are two scripts. **Use `serve.sh` unless you are editing code.**

| | `serve.sh` | `dev.sh` |
|---|---|---|
| Open | `http://127.0.0.1:8000` | `http://localhost:5173` |
| Picks up code edits | No — restart to rebuild | Yes, immediately |
| Processes | One | Two |
| For | Using the app | Working on the app |

Both read and write the same database in `data/`, so nothing about your cars or history
differs between them and you can switch back and forth freely. Ctrl-C stops either one.

### Normal use — `serve.sh`

```bash
./scripts/serve.sh
```

This runs the app the way it is meant to run. It compiles the frontend into static files
and hands them to the Python backend, so a single process serves everything from a single
address: **http://127.0.0.1:8000**. No development tooling is involved and nothing else is
listening.

The tradeoff is that it builds on every start — a few seconds once npm's cache is warm,
a minute or two the very first time — and a running instance will not notice changes to
the source. Edit a file and you must stop and start it again to see the difference.

This is what you want for ordinary use, and it is the only one you need on a machine where
you are not developing.

To use a different port:

```bash
MT_PORT=9000 ./scripts/serve.sh
```

### Working on the code — `dev.sh`

```bash
./scripts/dev.sh
```

This runs the app in two halves so it can react to your edits:

- The **API** on port 8000, which restarts itself whenever you save a `.py` file.
- The **Vite development server** on port 5173, which pushes frontend changes straight
  into the browser, usually without even reloading the page.

Open **http://localhost:5173**. Vite serves the page and quietly forwards `/api` calls
through to the backend, which keeps the browser talking to a single origin — the session
cookie then behaves exactly as it does in the built app. Going to port 8000 directly during
development still answers for the API, but serves whatever `serve.sh` last built — a stale
copy of the app, or nothing at all if you have never run it — rather than the code you are
editing.

That instant feedback is the entire reason this script exists. It buys you nothing if you
are not writing code, and it costs two processes and two ports. Both halves start and stop
together, and if either dies the script exits rather than leaving half the app running and
looking healthy.

> **Use `localhost`, not `127.0.0.1`.** Vite listens on the IPv6 loopback, so
> `http://127.0.0.1:5173` simply refuses the connection — which looks exactly like the
> server having failed to start. This applies only to port 5173; the API on 8000 answers
> to both.

---

## Stopping the app

Press **Ctrl-C** in the terminal where you started it. Both scripts shut down everything
they started, including the background processes those spawn.

To confirm nothing is left behind:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
lsof -nP -iTCP:5173 -sTCP:LISTEN
```

No output from both means it is fully stopped.

If the terminal is gone and something is still holding a port — a crash, or a window
closed without Ctrl-C — stop it by port:

```bash
lsof -ti :8000 | xargs kill
lsof -ti :5173 | xargs kill
```

Nothing is lost by stopping the app at any moment. Every change is written to the database
as you make it; there is no unsaved state.

---

## Using it from your phone or another computer

By default the app only listens to the machine it runs on. To reach it from elsewhere on
your home network:

```bash
./scripts/serve.sh --host 0.0.0.0
```

Then browse to `http://<that machine's LAN IP>:8000` — something like
`http://192.168.1.50:8000`. Find the address with `ipconfig getifaddr en0` on macOS or
`hostname -I` on Linux.

Two things to know:

- This is plain HTTP with no encryption, which is why it is meant for your own network and
  not the open internet.
- If you use the *development* server this way, add the address to `MT_CORS_ORIGINS` (see
  [Configuration](#configuration-reference)). `serve.sh` needs no such setting, because
  everything is served from one origin.

---

## Updating to a newer version

```bash
git pull

cd backend
.venv/bin/python -m pip install -e .   # in case dependencies changed
.venv/bin/alembic upgrade head          # in case the database schema changed
cd ..
```

Then start the app as usual — `serve.sh` rebuilds the frontend every time, so there is
nothing else to do.

Take a backup first if the update looks substantial: **Settings → Export → Full backup**,
or just copy `data/`. Migrations are one-way.

---

## Managing accounts

Run these from the `backend` directory.

```bash
.venv/bin/python -m app.cli list-users
.venv/bin/python -m app.cli create-user <username> --display-name "Their Name"
.venv/bin/python -m app.cli reset-password <username>
```

`reset-password` is the way back in if a password is forgotten — it prompts for a new one
and does not ask for the old one. Display names and password changes can also be done in
the app, under Settings.

Every command prints which database it is about to touch before it does anything.

---

## Backups

Two independent mechanisms, worth understanding because they cover different failures.

**The `data/` directory** holds the database, the session signing key, and automatic
snapshots. Copying it captures everything. Any ordinary backup tool that includes your
home directory already covers this.

**JSON exports** from Settings are a portable, human-readable full copy. Use them to move
between machines, or to keep a known-good state before something risky.

The app also takes an automatic snapshot into `data/backups/` immediately before any
restore, named `pre-import-<timestamp>.json`. That file is your way back if you restore
the wrong thing. These accumulate; delete old ones whenever you like.

---

## Experimenting safely

To try things out without touching your real cars and history, point the app at a scratch
database:

```bash
./scripts/newdb.sh                 # creates data-dev/, migrated and seeded
cd backend && MT_DATA_DIR="$PWD/../data-dev" .venv/bin/python -m app.cli create-user barry --display-name "Barry"
cd ..
MT_DATA_DIR="$PWD/data-dev" ./scripts/dev.sh
```

The scratch copy has its own database, its own accounts, and its own backups. Delete
`data-dev/` when finished.

While the app is on a scratch database, an amber badge appears in the header and on the
sign-in screen. Your real data shows no badge — the absence is the normal state. Settings
always states which database is open, whichever one it is.

`newdb.sh` refuses to target `data/`, so it cannot overwrite the real database.

---

## Configuration reference

Every setting is optional. Set them as environment variables, or put them in
`backend/.env` (copy [`backend/.env.example`](../backend/.env.example) to start). A real
environment variable wins over a value in `.env`, so `.env` can hold your usual setup
while a one-off override changes it for a single run.

| Setting | Default | What it does |
|---|---|---|
| `MT_DATA_DIR` | `<repo>/data` | Where the database, snapshots, and session key live. Point it elsewhere for a separate install. |
| `MT_DATABASE_URL` | derived from `MT_DATA_DIR` | Full SQLAlchemy URL, if you need the database somewhere unusual. |
| `MT_SECRET_KEY` | generated on first run | Signs session cookies. Generated into `data/.secret_key` if unset. Setting it explicitly means sessions survive resetting the data directory. |
| `MT_SESSION_MAX_AGE` | `1209600` (14 days) | How long you stay signed in. |
| `MT_CORS_ORIGINS` | localhost:5173 | Origins allowed to call the API. Only matters for the development server reached over the network. |
| `MT_DUE_SOON_METER_THRESHOLD` | `500` | How many miles ahead a service starts reading as "Due soon". |
| `MT_DUE_SOON_DAY_THRESHOLD` | `30` | How many days ahead a service starts reading as "Due soon". |
| `MT_PORT` | `8000` | Port for `serve.sh`. |

---

## Troubleshooting

### "Could not reach the server. Is the backend running?"

The page loaded but the API is not answering. Either the backend is not running, or it
stopped after the page was opened.

Check it:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/api/health
```

`200` means it is up, so the problem is elsewhere. Anything else — or an error — means it
is not; start it again with `./scripts/serve.sh` and look at that terminal for the reason
it stopped.

### "Request failed (502)"

Specific to the development server: Vite is running and served you the page, but it cannot
reach the backend behind it. The backend half has died. Stop `dev.sh` with Ctrl-C and start
it again, then read the output for what went wrong.

### "Address already in use" on startup

A previous run is still going. Find and stop it:

```bash
lsof -ti :8000 | xargs kill
```

Then start again. Use `:5173` for the development server.

### Sign-in says the password is wrong, and you are sure it isn't

Look for an amber badge on the sign-in screen. If there is one, you are on a **scratch
database**, which has its own separate accounts — your real password is not valid there.
Stop the app and start it without `MT_DATA_DIR` set.

If there is no badge, reset the password:

```bash
cd backend && .venv/bin/python -m app.cli reset-password <username>
```

### The app loads but every page shows an error

Usually the database has not been created or migrated yet. From `backend`:

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli seed
```

### The service dropdown is empty when logging maintenance

The service types were never seeded:

```bash
cd backend && .venv/bin/python -m app.cli seed
```

### You edit a file and the browser doesn't change

Only relevant when running `dev.sh`. The file watcher has occasionally been seen to stop
noticing changes, leaving the old version being served indefinitely. Stop with Ctrl-C and
start again. To confirm that is what happened, check whether the server is serving what is
actually on disk:

```bash
curl -s http://localhost:5173/src/App.tsx | head -20
```

### You are not sure which database the app is using

Look at the terminal where it started. Both the app and every CLI command print a line
like:

```
Database: /path/to/maintenance_tracker/data/maintenance.db  (default)
```

`(default)` is your real data. `(MT_DATA_DIR override)` is a scratch copy. In the app, the
Database section of Settings says the same thing.

### Starting over completely

This destroys everything. Take a backup first if you might want it back.

```bash
rm -rf data
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli seed
.venv/bin/python -m app.cli create-user barry --display-name "Barry"
```
