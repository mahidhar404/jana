#!/bin/bash
# Blocks shell commands that would destroy something this project cannot rebuild.
#
# Learner history lives in data/chroma (and the pre-Chroma SQLite in
# data/archive). The corpus and the clips are not in git either. These rules
# protect what a checkout cannot rebuild.

set -uo pipefail
input=$(cat)
cmd=$(jq -r '.tool_input.command // ""' <<<"$input")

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

# The event log is append-only. This is invariant 1 and it is enforced by DB
# triggers too, but sqlite3 on the command line can drop the triggers first.
if grep -Eqi '(update|delete[[:space:]]+from|drop[[:space:]]+table)[[:space:]]+.*\bevent\b' <<<"$cmd"; then
  deny "Invariant 1: the event log is append-only. Mutating 'event' destroys the
only non-rebuildable state in this project. If a fact was recorded wrongly, append a
correcting event instead."
fi

# Secrets. .env holds the provider keys; nothing should ever print them.
if grep -Eq '(cat|less|more|head|tail|bat|strings|xxd|od)[[:space:]]+[^|;]*\.env([[:space:]]|$)' <<<"$cmd"; then
  deny "Refusing to print .env — it holds live API keys. Read .env.example for the
shape, or check a specific variable is set with: test -n \"\$ANTHROPIC_API_KEY\""
fi

# The corpus, the clips, and the learner's history are not in git.
if grep -Eq 'rm[[:space:]]+(-[a-zA-Z]+[[:space:]]+)*.*data/(raw|clips|chroma|archive)' <<<"$cmd"; then
  deny "That deletes data this checkout cannot rebuild. data/chroma is the learner's
history and the story store. data/archive is the pre-Chroma SQLite. data/raw is the
corpus. data/clips is the aligned audio. If you genuinely mean to clear it, the user
should run that command themselves."
fi

# Force-push rewrites published history on a public repository.
if grep -Eq 'git[[:space:]]+push[^|;]*(--force([^-]|$)|-f[[:space:]])' <<<"$cmd"; then
  deny "Force-push to a public repo rewrites history others may have pulled.
Use --force-with-lease, and only after the user has asked for it explicitly."
fi

# The pre-commit hook runs every check; skipping it commits code nobody has checked.
if grep -Eq 'git[[:space:]]+commit\b' <<<"$cmd" && grep -Eq '(--no-verify|[[:space:]]-[a-zA-Z]*n[a-zA-Z]*([[:space:]]|$))' <<<"$cmd"; then
  deny "Never skip the pre-commit hook. If a check fails, fix the code; if a rule
looks wrong, raise it with Mahi (docs/PROCESS.md)."
fi

# data/README.md and data/raw/.gitkeep are the only data paths that belong in git.
# .gitignore already stops a plain `git add -A`. This catches `git add -f` and any
# other staging command that names a private path. The two allowed paths are
# stripped first, so a command that stages only those is let through.
if grep -Eq 'git[[:space:]]+(add|stage)\b' <<<"$cmd" && grep -Eq 'data/' <<<"$cmd"; then
  stripped=$(sed -E 's#data/README\.md##g; s#data/raw/\.gitkeep##g' <<<"$cmd")
  if grep -Eq 'data/' <<<"$stripped"; then
    deny "data/README.md and data/raw/.gitkeep are the only data paths that belong in
git. Everything else under data/ is learner history (chroma, archive), the corpus,
clips, model weights, or training data. See data/README.md."
  fi
fi

exit 0
