#!/usr/bin/env bash
# cram dev runner
# - sets up backend venv on first run
# - starts the TUI which spawns the backend

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
TUI="$ROOT/tui"

# 0. load .env
if [[ -f "$ROOT/.env" ]]; then
  set -a
  source "$ROOT/.env"
  set +a
fi

# 1. backend venv
if [[ ! -d "$BACKEND/.venv" ]]; then
  echo ">> creating backend venv"
  python3 -m venv "$BACKEND/.venv"
  "$BACKEND/.venv/bin/pip" install -q -e "$BACKEND[dev]"
fi

# 2. config
CONFIG="$HOME/.config/cram/config.yaml"
if [[ ! -f "$CONFIG" ]]; then
  mkdir -p "$(dirname "$CONFIG")"
  cp "$ROOT/config.example.yaml" "$CONFIG"
  echo ">> wrote $CONFIG — edit it (set OLLAMA_CLOUD_API_KEY or GROQ_API_KEY) then re-run"
  exit 0
fi

# 3. tui deps
if [[ ! -d "$TUI/node_modules" ]]; then
  echo ">> installing tui deps"
  (cd "$TUI" && npm install)
fi

# 4. run
cd "$TUI"
export PATH="$BACKEND/.venv/bin:$PATH"
exec npx tsx src/app.tsx --config "$CONFIG"
