#!/usr/bin/env bash
#
# Bootstrap a scratch database to experiment against, leaving the real one alone.
#
#   ./scripts/newdb.sh                 -> data-dev/
#   ./scripts/newdb.sh data-scratch    -> data-scratch/
#
# Then run the app against it:
#
#   MT_DATA_DIR="$PWD/data-dev" ./scripts/dev.sh
#
# To start from a copy of your real data instead of an empty database, export a
# JSON backup from Settings in the running app and restore it into this one.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/backend/.venv"
TARGET="${1:-data-dev}"

# Relative paths are resolved against the repo root, not wherever this was run
# from, so the printed MT_DATA_DIR line is always correct.
case "$TARGET" in
  /*) DATA_DIR="$TARGET" ;;
   *) DATA_DIR="$ROOT/$TARGET" ;;
esac

if [[ ! -x "$VENV/bin/alembic" ]]; then
  echo "No virtualenv at backend/.venv. See the README's Getting started section." >&2
  exit 1
fi

if [[ "$DATA_DIR" == "$ROOT/data" ]]; then
  echo "Refusing to target data/ — that is the real database, not a scratch one." >&2
  exit 1
fi

if [[ -e "$DATA_DIR/maintenance.db" ]]; then
  echo "$DATA_DIR/maintenance.db already exists. Delete it first, or pick another name." >&2
  exit 1
fi

export MT_DATA_DIR="$DATA_DIR"
cd "$ROOT/backend"

echo "Creating a scratch database at $DATA_DIR"
"$VENV/bin/alembic" upgrade head
"$VENV/bin/python" -m app.cli seed

echo
echo "Now create an account:"
echo "  cd backend && MT_DATA_DIR=\"$DATA_DIR\" .venv/bin/python -m app.cli create-user barry --display-name \"Barry\""
echo
echo "Then run the app against it:"
echo "  MT_DATA_DIR=\"$DATA_DIR\" ./scripts/dev.sh"
