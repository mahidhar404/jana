#!/bin/bash
# Injects live project state at session start, so a session begins with facts
# rather than with assumptions from a stale summary.

set -uo pipefail
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$root" 2>/dev/null || exit 0

db="data/jana.db"
echo "## Jana — live state at session start"
echo

if [ -f "$db" ] && command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "$db" <<'SQL' 2>/dev/null | sed 's/|/: /'
SELECT 'events', count(*) FROM event;
SELECT 'items', count(*) FROM item;
SELECT 'exercises banked', count(*) FROM exercise;
SELECT 'clips', count(*) FROM clip;
SELECT 'embeddings', count(*) FROM embedding;
SQL
  last=$(sqlite3 "$db" "SELECT max(created_at) FROM event" 2>/dev/null)
  [ -n "$last" ] && echo "last event: $last"
else
  echo "database absent — run: uv run python -m backend.ingest"
fi

echo
if pgrep -f "uvicorn backend.web" >/dev/null 2>&1; then
  echo "server: RUNNING on :8420"
else
  echo "server: not running (uv run uvicorn backend.web:app --port 8420)"
fi

# A built bundle older than its source is the single most common cause of
# "my change did not appear".
if [ -d backend/static/app ] && [ -d web/src ]; then
  newest_src=$(find web/src -type f -newer backend/static/app/index.html 2>/dev/null | head -1)
  [ -n "$newest_src" ] && echo "WARNING: web/src is newer than the built bundle — run: cd web && npm run build"
fi
exit 0
