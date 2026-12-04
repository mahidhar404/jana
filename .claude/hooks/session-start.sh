#!/bin/bash
# Injects live project state at session start, so a session begins with facts
# rather than with assumptions from a stale summary.

set -uo pipefail
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$root" 2>/dev/null || exit 0

echo "## Jana — live state at session start"
echo

if [ -d data/chroma ] && [ -f data/chroma/chroma.sqlite3 ]; then
  uv run python - <<'PY' 2>/dev/null || echo "chroma: present (counts unavailable)"
from backend import store
for name, n in store.counts().items():
    print(f"{name}: {n}")
PY
elif [ -f data/archive/jana-before-reset-2026-12-04.db ]; then
  echo "chroma absent — archived SQLite is in data/archive/"
  echo "rebuild: uv run python -m backend.migrate_chroma"
else
  echo "workspace absent — run: uv run python -m backend.ingest"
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
