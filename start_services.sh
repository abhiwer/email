#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
MAIL_SERVER_DIR="$ROOT_DIR/mail_server"

declare -a CHILD_PIDS=()

echo "🗄️  Checking local Postgres..."
if command -v pg_isready >/dev/null 2>&1; then
  pg_isready || true
else
  echo "pg_isready not found; ensure Postgres is running at $DATABASE_URL"
fi

echo "🐍 Preparing Python environment..."
cd "$MAIL_SERVER_DIR/fastapi_api"
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cd "$MAIL_SERVER_DIR"

start_service() {
  local name="$1"
  shift
  echo "🚀 Starting $name..."
  "$@" &
  CHILD_PIDS+=("$!")
}

start_service "FastAPI backend" bash -c "cd \"$MAIL_SERVER_DIR/fastapi_api\" && . .venv/bin/activate && python3 -m app.main"
start_service "Inbound SMTP service" bash -c "cd \"$MAIL_SERVER_DIR/fastapi_api\" && . .venv/bin/activate && python3 -m app.services.inbound_smtp"
start_service "IMAP service" bash -c "cd \"$MAIL_SERVER_DIR/fastapi_api\" && . .venv/bin/activate && python3 -m app.services.imap_server"
start_service "Outbound worker" bash -c "cd \"$MAIL_SERVER_DIR/fastapi_api\" && . .venv/bin/activate && python3 -m app.services.outbound_worker"

cleanup() {
  echo
  echo "🛑 Shutting down services..."
  for pid in "${CHILD_PIDS[@]:-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid"
    fi
  done
  wait "${CHILD_PIDS[@]:-}" 2>/dev/null || true
}

trap cleanup EXIT

echo
echo "📦 Installing frontend dependencies and starting dev server..."
cd "$MAIL_SERVER_DIR/frontend"
npm install
npm run dev
