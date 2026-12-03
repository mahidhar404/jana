#!/bin/bash
# Blocks shell commands that would destroy something this project cannot rebuild.
#
# The event log and the corpus are the two irreplaceable assets here. Everything
# else — the database, the clips, the derived tables — regenerates. These rules
# protect what does not.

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

# The corpus is 110 GB that took hours to download and is not in git.
if grep -Eq 'rm[[:space:]]+(-[a-zA-Z]+[[:space:]]+)*.*data/(raw|clips)' <<<"$cmd"; then
  deny "That deletes ingested corpus data. data/raw is 110 GB not in git;
data/clips is 378 minutes of aligned audio that took ~36 min of whisper to produce.
If you genuinely mean to clear it, the user should run that command themselves."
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

# data/ must never enter git — corpus, derived DB, and clips cut from purchased video.
# .gitignore already stops a plain `git add -A`, so what this really catches is the
# deliberate override, `git add -f data/...`. Matching any staging command that names
# data/ covers both without reasoning about flag order.
if grep -Eq 'git[[:space:]]+(add|stage)\b' <<<"$cmd" && grep -Eq 'data/' <<<"$cmd"; then
  deny "data/ is gitignored deliberately: it holds the 110 GB corpus, a derived
database that rebuilds from the event log, and 188 MB of clips cut from purchased
course video that cannot be redistributed. Nothing under data/ belongs in the repo."
fi

exit 0
