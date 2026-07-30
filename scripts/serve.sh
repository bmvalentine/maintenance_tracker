#!/usr/bin/env bash
#
# Build the frontend and serve the whole app from one port, the way it runs when
# it isn't being worked on. No Vite, no proxy, no CORS: the API serves the
# compiled SPA itself.
#
# Pass --host 0.0.0.0 to reach it from another device on the home network.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/backend/.venv"
PORT="${MT_PORT:-8000}"

if [[ ! -x "$VENV/bin/uvicorn" ]]; then
  echo "No virtualenv at backend/.venv. See the README's Getting started section." >&2
  exit 1
fi

if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  echo "Installing frontend dependencies..."
  (cd "$ROOT/frontend" && npm install)
fi

echo "Building frontend..."
(cd "$ROOT/frontend" && npm run build)

echo
echo "  App:      http://127.0.0.1:$PORT"
echo "  API docs: http://127.0.0.1:$PORT/docs"
echo

cd "$ROOT/backend"
exec "$VENV/bin/uvicorn" app.main:app --port "$PORT" "$@"
