#!/bin/bash
# Enforces invariant 2 at edit time: derived tables are written only by project.py.
#
# A convention documented in CLAUDE.md can be forgotten mid-task. This cannot.
# The check is on the text being written, so it catches the write before it lands
# rather than at review time.

set -uo pipefail
input=$(cat)
path=$(jq -r '.tool_input.file_path // ""'  <<<"$input")
body=$(jq -r '(.tool_input.content // "") + "\n" + (.tool_input.new_string // "")' <<<"$input")

deny() {
  jq -n --arg reason "$1" '{
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: $reason
    }
  }'
  exit 0
}

case "$path" in
  *.env) deny "Refusing to write .env — it holds live API keys and is gitignored.
Edit .env.example instead if the variable shape is changing." ;;
esac

# The invariant concerns Python inside backend/ — that is the only place code can
# actually write to these tables. Scoping the check here rather than to every file
# matters: an over-broad guard blocks documentation and test harnesses that merely
# *mention* the SQL, and a guard that cries wolf gets switched off.
case "$path" in
  */backend/project.py) exit 0 ;;          # project.py owns them
  */backend/*.py) ;;                        # in scope
  *) exit 0 ;;                           # everything else cannot violate it
esac

if grep -Eqi '(insert[[:space:]]+(or[[:space:]]+\w+[[:space:]]+)?into|update|delete[[:space:]]+from)[[:space:]]+.*\b(item_state|grammar_state|confusion_edge)\b' <<<"$body"; then
  deny "Invariant 2: item_state, grammar_state and confusion_edge are derived
tables written only by project.py. They must stay droppable and rebuildable from the
event log alone — that property is what let FSRS replace the placeholder scheduler
without migrating a row.

What you want instead: append an event (events.append), then handle that kind in
project.py's projector. Add a projector test with it."
fi

exit 0
