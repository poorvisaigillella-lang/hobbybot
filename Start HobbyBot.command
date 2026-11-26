#!/bin/bash
# Double-click this file to start HobbyBot. Close this window (or press Ctrl+C) to stop it.

cd "$(dirname "$0")" || exit 1
ROOT="$(pwd)"

echo "==============================================="
echo "   Starting HobbyBot..."
echo "==============================================="

# --- Backend setup (first run only) ---
cd "$ROOT/backend" || exit 1
if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "First run: installing Python packages (this takes a minute)..."
  python3 -m venv .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r requirements.txt || {
    echo "Could not install Python packages. Is Python 3 installed?"; read -r -p "Press Enter to close."; exit 1; }
fi
if [ ! -f ".env" ]; then
  cp .env.example .env
  SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
  sed -i '' "s|JWT_SECRET_KEY=.*|JWT_SECRET_KEY=$SECRET|" .env
fi

# --- Frontend setup (first run only) ---
cd "$ROOT/frontend" || exit 1
if [ ! -d "node_modules" ]; then
  echo "First run: installing website packages (this takes a minute)..."
  npm install --no-fund --no-audit || {
    echo "Could not install packages. Is Node.js installed? (https://nodejs.org)"; read -r -p "Press Enter to close."; exit 1; }
fi

# --- Free the ports in case an old copy is still running ---
lsof -ti :8000 | xargs kill 2>/dev/null
lsof -ti :5173 | xargs kill 2>/dev/null
sleep 1

# --- Start both servers ---
cd "$ROOT/backend" && .venv/bin/uvicorn app.main:app --port 8000 > "$ROOT/backend/server.log" 2>&1 &
BACKEND_PID=$!
cd "$ROOT/frontend" && npm run dev -- --host 127.0.0.1 > "$ROOT/frontend/server.log" 2>&1 &
FRONTEND_PID=$!

cleanup() {
  echo ""
  echo "Stopping HobbyBot..."
  kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
  lsof -ti :8000 | xargs kill 2>/dev/null
  lsof -ti :5173 | xargs kill 2>/dev/null
  exit 0
}
trap cleanup INT TERM HUP

# Wait until the website answers, then open it in the browser.
for _ in $(seq 1 60); do
  if curl -s http://127.0.0.1:5173/api/health | grep -q '"ok"'; then break; fi
  sleep 1
done

if curl -s http://127.0.0.1:5173/api/health | grep -q '"ok"'; then
  echo ""
  echo "  HobbyBot is running at:  http://127.0.0.1:5173"
  echo ""
  echo "  Keep this window open while you use it."
  echo "  Press Ctrl+C (or close this window) to stop."
  open "http://127.0.0.1:5173"
else
  echo "HobbyBot did not start. Details are in backend/server.log and frontend/server.log"
fi

wait
