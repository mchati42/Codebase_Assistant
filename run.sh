#!/usr/bin/env bash
# One-command local runner for Codebase Assistant.
# Usage: ./run.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
BACKEND_PID=""
FRONTEND_PID=""

kill_tree() {
  local pid="$1"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
  fi
}

cleanup() {
  kill_tree "$FRONTEND_PID"
  kill_tree "$BACKEND_PID"
}
trap cleanup EXIT INT TERM

# Backend
if curl -s --max-time 2 http://127.0.0.1:8000/health >/dev/null 2>&1; then
  echo "Backend already running on http://127.0.0.1:8000"
else
  cd "$BACKEND"
  if [ ! -f .env ]; then
    echo "Creating backend/.env from .env.example..."
    cp "$ROOT/.env.example" .env
    chmod 600 .env
  fi
  if [ ! -x ".venv/bin/uvicorn" ]; then
    echo "Installing backend dependencies..."
    if command -v uv >/dev/null 2>&1; then
      uv sync
    else
      python3 -m venv .venv
      .venv/bin/pip install --upgrade pip
      .venv/bin/pip install -e .
    fi
  fi
  echo "Starting backend..."
  setsid .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
  BACKEND_PID=$!
  for _ in $(seq 1 30); do
    if curl -s --max-time 1 http://127.0.0.1:8000/health >/dev/null 2>&1; then
      break
    fi
    sleep 0.5
  done
fi

# Frontend
if curl -s --max-time 2 http://localhost:5173 >/dev/null 2>&1; then
  echo "Frontend already running on http://localhost:5173"
else
  cd "$FRONTEND"
  if [ ! -d node_modules ]; then
    echo "Installing frontend dependencies..."
    npm install
  fi
  echo "Starting frontend..."
  setsid npm run dev -- --host 0.0.0.0 &
  FRONTEND_PID=$!
  for _ in $(seq 1 30); do
    if curl -s --max-time 1 http://localhost:5173 >/dev/null 2>&1; then
      break
    fi
    sleep 0.5
  done
fi

echo
echo "App running:   http://localhost:5173"
echo "API docs:      http://localhost:8000/docs"
echo "Press Ctrl+C to stop."
echo

wait
