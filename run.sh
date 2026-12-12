#!/bin/zsh
# Start Sauti Tech Studio -> http://localhost:8800
cd "$(dirname "$0")"
PORT=$(grep -E '^PORT=' .env | cut -d= -f2); PORT=${PORT:-8800}
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
