---
description: The verification sequence to run before claiming work is done or committing. Runs tests, checks the invariants hold, confirms the frontend is built, and reports honestly.
when_to_use: Before saying a change is complete, before committing, or whenever the user asks whether something actually works.
argument-hint: "[optional: area to focus on]"
allowed-tools: Bash, Read, Grep
---

# Ship check

The purpose is to make "done" mean something. Run every step, report what actually
happened, and **never summarise a failure as a success**.

## 1. The suite

```bash
uv run python -m unittest discover -s backend/tests -t . 2>&1 | tail -20
```

All green or it is not done. If a test fails, read the assertion before touching code —
in this repo the test has been right more often than the code, and at least once the
reverse. Decide with evidence.

## 2. The architecture invariant

The load-bearing property is that derived state rebuilds from the log:

```bash
uv run python -m backend.project rebuild
```

If this errors or changes counts unexpectedly, the projector and the log have diverged,
which is more serious than any failing test.

## 3. The hooks still guard

```bash
.claude/hooks/selftest.sh
```

A guard that silently stopped matching is worse than no guard, because it is trusted.

## 4. The frontend is actually built

If anything under `web/src/` changed:

```bash
cd web && npm run build
```

FastAPI serves the built bundle. An unbuilt change is invisible in the browser and
has repeatedly produced "it doesn't work" for code that was correct.

## 5. It runs

Start the server and request a real endpoint. `curl -s -o /dev/null -w "%{http_code}"`
against `/` and one API route. A 200 from the index proves the bundle is served; a 200
from an API route proves the backend imported.

For a UI change, **look at it** — take a screenshot through the browser tools. "The code
looks right" is not verification for anything visual.

## 6. Report

State plainly:

- what was run, and the actual result
- what was **not** run, and why
- anything still broken

If a step was skipped, say so. A green report that skipped step 4 is the exact failure
this skill exists to prevent.
