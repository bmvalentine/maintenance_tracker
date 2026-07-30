#!/usr/bin/env bash
#
# Development: API on :8000 with reload, Vite on :5173 with hot module reload.
# Open http://localhost:5173 — Vite proxies /api through to the backend.
#
# For a single-port run of the built app, use scripts/serve.sh instead.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/backend/.venv"

if [[ ! -x "$VENV/bin/uvicorn" ]]; then
  echo "No virtualenv at backend/.venv. See the README's Getting started section." >&2
  exit 1
fi

if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  echo "Installing frontend dependencies..."
  (cd "$ROOT/frontend" && npm install)
fi

# Job control, so each background job below leads its own process group. Both
# servers spawn children of their own — uvicorn's reloader forks a worker, npm
# forks vite — and signalling the group is what actually stops those too.
set -m

# Otherwise Ctrl-C leaves something holding a port and the next run fails with
# "address already in use".
pids=()
cleanup() {
  trap - EXIT INT TERM
  # The array may still be empty if we failed before starting anything, which
  # would otherwise trip `set -u` on the way out.
  for pid in ${pids[@]+"${pids[@]}"}; do
    kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

(cd "$ROOT/backend" && "$VENV/bin/uvicorn" app.main:app --reload --port 8000 "$@") &
pids+=($!)

(cd "$ROOT/frontend" && npm run dev) &
pids+=($!)

echo
echo "  App:      http://localhost:5173"
echo "  API docs: http://127.0.0.1:8000/docs"
echo "  Ctrl-C to stop both."
echo

# Exit as soon as either side dies, rather than leaving one half running and
# looking like the app is fine. Polling rather than `wait -n`, which macOS's
# bash 3.2 does not have.
while :; do
  for pid in "${pids[@]}"; do
    kill -0 "$pid" 2>/dev/null || exit 1
  done
  sleep 1
done
