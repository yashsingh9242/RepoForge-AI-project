#!/bin/sh
set -e
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Starting RepoForge AI Backend (http://localhost:8000)..."
(
  cd "$ROOT_DIR/RepoForge-AI-Backend"
  if [ ! -d ".venv" ]; then python3 -m venv .venv; fi
  . .venv/bin/activate
  if [ ! -f ".env" ]; then cp .env.example .env; fi
  uvicorn app.main:app --reload --port 8000
) &
BACKEND_PID=$!

echo "Starting RepoForge AI Frontend (http://localhost:5173)..."
(
  cd "$ROOT_DIR/RepoForge-AI-Frontend"
  if [ ! -d "node_modules" ]; then npm install; fi
  npm run dev
) &
FRONTEND_PID=$!

trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true' EXIT INT TERM
wait
