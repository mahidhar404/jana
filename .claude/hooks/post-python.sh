#!/bin/bash
# Syntax-checks Python the moment it is written, and flags the one mistake in this
# codebase that fails silently rather than loudly.

set -uo pipefail
input=$(cat)
path=$(jq -r '.tool_input.file_path // ""' <<<"$input")

case "$path" in
  *.py) ;;
  *) exit 0 ;;
esac
[ -f "$path" ] || exit 0

root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
py="$root/.venv/bin/python"
[ -x "$py" ] || py="$(command -v python3)"
[ -n "$py" ] || exit 0

notes=""

if ! err=$("$py" -m py_compile "$path" 2>&1); then
  notes="SYNTAX ERROR — this file will not import:
$err"
fi

# A generated shape gaining an English scaffolding field without a matching
# STRUCTURAL_KEYS entry produces a silent 100% template-fallback rate: nothing
# errors, the feature merely becomes slow and repetitive. It has happened twice.
case "$path" in
  */backend/modules.py|*/backend/teile.py|*/backend/grammar.py|*/backend/story.py)
    if grep -Eq '"(why|explanation|hint_en|instruction_en|note|rule|feedback|translation)"' "$path"; then
      if ! grep -q 'STRUCTURAL_KEYS' "$path" && ! grep -q 'from .modules import\|from backend.modules import\|STRUCTURAL_KEYS' "$path"; then
        notes="${notes}
English scaffolding field names appear here. Confirm every non-German key is listed
in agent/structured.py STRUCTURAL_KEYS — if one is missing, lexicon validation rejects the whole
exercise for containing English and it falls back to a template on every call,
silently."
      fi
    fi ;;
esac

if [ -n "$notes" ]; then
  jq -n --arg n "$notes" '{
    hookSpecificOutput: {
      hookEventName: "PostToolUse",
      additionalContext: $n
    }
  }'
fi
exit 0
