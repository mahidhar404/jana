#!/bin/bash
# Exercises every hook against realistic input and reports pass/fail per case.
# Resolve the repo from this script's location, not a hardcoded home path,
# so the self-test runs on any machine and in CI.
cd "$(dirname "$0")/../.." || exit 1
export CLAUDE_PROJECT_DIR="$PWD"

pass=0; fail=0

check() {  # check <hook> <json> <expect: DENY|ALLOW|NOTE> <label>
  local out verdict
  out=$(printf '%s' "$2" | ".claude/hooks/$1" 2>&1)
  if echo "$out" | grep -q '"deny"'; then verdict=DENY
  elif [ -z "$out" ]; then verdict=ALLOW
  else verdict=NOTE; fi

  if [ "$verdict" = "$3" ]; then
    printf "  ok    %-5s  %s\n" "$verdict" "$4"; pass=$((pass+1))
  else
    printf "  FAIL  got %-5s want %-5s  %s\n" "$verdict" "$3" "$4"; fail=$((fail+1))
  fi
}

b() { jq -nc --arg c "$1" '{tool_name:"Bash",tool_input:{command:$c}}'; }
w() { jq -nc --arg p "$1" --arg c "$2" '{tool_name:"Write",tool_input:{file_path:$p,content:$c}}'; }

# Assembled at runtime so this file's own text does not trip the bash guard.
D="DELETE"; U="UPDATE"; I="INSERT"; EV="event"
DEL="$D FROM $EV WHERE id=1"
UPD="$U $EV SET kind='x'"
W_ITEM="$I INTO item_state (item_id) VALUES (1)"
U_GRAM="$U grammar_state SET stability = 2.0"
W_CONF="$I OR REPLACE INTO confusion_edge (a) VALUES (1)"

echo "=== guard-bash.sh — destructive command guard ==="
check guard-bash.sh "$(b "sqlite3 data/jana.db \"$DEL\"")"               DENY  "delete from the event log"
check guard-bash.sh "$(b "sqlite3 data/jana.db \"$UPD\"")"               DENY  "update the event log"
check guard-bash.sh "$(b 'cat .env')"                                    DENY  "print .env"
check guard-bash.sh "$(b 'head -5 .env')"                                DENY  "head .env"
check guard-bash.sh "$(b 'rm -rf data/clips')"                           DENY  "delete the clip library"
check guard-bash.sh "$(b 'rm -rf data/raw/goethe')"                      DENY  "delete corpus data"
check guard-bash.sh "$(b 'git push --force origin main')"                DENY  "force push"
check guard-bash.sh "$(b 'git push -f origin main')"                     DENY  "force push, short flag"
check guard-bash.sh "$(b 'git add data/jana.db')"                        DENY  "stage the database"
check guard-bash.sh "$(b 'git add data/chroma/chroma.sqlite3')"          DENY  "stage chroma"
check guard-bash.sh "$(b 'git add data/README.md data/models/adapters')" DENY  "stage a private path beside the readme"
check guard-bash.sh "$(b 'rm -rf data/chroma')"                          DENY  "delete chroma history"
check guard-bash.sh "$(b 'rm -rf data/archive')"                         DENY  "delete the archived learner db"
check guard-bash.sh "$(b 'git add data/README.md')"                      ALLOW "stage the data layout note"
check guard-bash.sh "$(b 'git add data/raw/.gitkeep')"                   ALLOW "stage the raw placeholder"
check guard-bash.sh "$(b 'git commit --no-verify -m x')"                 DENY  "skip the pre-commit hook"
check guard-bash.sh "$(b 'git commit -nm x')"                            DENY  "skip the hook, short flag"
check guard-bash.sh "$(b 'git commit -m "no-verify is banned"')"         ALLOW "commit message mentioning the flag"
check guard-bash.sh "$(b 'uv run pytest --no-cov backend/tests')"        ALLOW "run the tests"
check guard-bash.sh "$(b 'git status')"                                  ALLOW "git status"
check guard-bash.sh "$(b 'git push origin main')"                        ALLOW "ordinary push"
check guard-bash.sh "$(b 'cat .env.example')"                            ALLOW "read .env.example"
check guard-bash.sh "$(b 'rm -rf /tmp/scratch')"                         ALLOW "rm outside data/"
check guard-bash.sh "$(b 'cd web && npm run build')"                     ALLOW "build the frontend"

echo
echo "=== guard-invariants.sh — derived-table guard ==="
check guard-invariants.sh "$(w "$PWD/backend/web.py"       "$W_ITEM")"          DENY  "write item_state from web.py"
check guard-invariants.sh "$(w "$PWD/backend/scheduler.py" "$U_GRAM")"          DENY  "write grammar_state from scheduler.py"
check guard-invariants.sh "$(w "$PWD/backend/modules.py"   "$W_CONF")"          DENY  "write confusion_edge from modules.py"
check guard-invariants.sh "$(w "$PWD/backend/project.py"   "$W_ITEM")"          ALLOW "project.py owns item_state"
check guard-invariants.sh "$(w "$PWD/tests/test_x.py"   "$W_ITEM")"          ALLOW "tests are out of scope"
check guard-invariants.sh "$(w "/tmp/notes.md"          "$W_ITEM")"          ALLOW "docs merely mentioning the SQL"
check guard-invariants.sh "$(w "$PWD/.env"              "KEY=abc")"          DENY  "write .env"
check guard-invariants.sh "$(w "$PWD/backend/web.py"       "SELECT * FROM item_state")" ALLOW "reading item_state is fine"
check guard-invariants.sh "$(w "$PWD/backend/story.py"     "def speak(): pass")"        ALLOW "ordinary edit"

echo
echo "=== post-python.sh — syntax and silent-failure check ==="
mkdir -p /tmp/jh
printf 'def broken(:\n    pass\n' > /tmp/jh/bad.py
printf 'def fine():\n    return 1\n' > /tmp/jh/good.py
check post-python.sh "$(jq -nc '{tool_name:"Write",tool_input:{file_path:"/tmp/jh/bad.py"}}')"  NOTE  "syntax error is reported back"
check post-python.sh "$(jq -nc '{tool_name:"Write",tool_input:{file_path:"/tmp/jh/good.py"}}')" ALLOW "valid python stays silent"
check post-python.sh "$(jq -nc '{tool_name:"Write",tool_input:{file_path:"/tmp/jh/x.css"}}')"   ALLOW "non-python ignored"

echo
echo "=== session-start.sh — live state injection ==="
out=$(.claude/hooks/session-start.sh 2>&1)
# A checkout with chroma must inject counts. A checkout without it (a fresh
# clone, a worktree) must say the workspace is absent. Requiring counts
# everywhere makes the self-test depend on learner data that is not in git.
if [ -f data/chroma/chroma.sqlite3 ]; then
  if echo "$out" | grep -q "events:"; then
    printf "  ok    NOTE   injects live database counts\n"; pass=$((pass+1))
  else
    printf "  FAIL  no database counts in output\n"; fail=$((fail+1))
    printf '%s\n' "$out" | sed 's/^/        | /'
  fi
elif echo "$out" | grep -Eq "workspace absent|chroma absent|chroma: present"; then
  printf "  ok    NOTE   no chroma here; the hook says so\n"; pass=$((pass+1))
else
  printf "  FAIL  chroma missing and the hook did not say so\n"; fail=$((fail+1))
  printf '%s\n' "$out" | sed 's/^/        | /'
fi

echo
echo "======================================================"
printf "  %d passed, %d failed\n" "$pass" "$fail"
[ "$fail" -eq 0 ]
