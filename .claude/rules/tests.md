---
paths:
  - "tests/**"
---

# Tests in this project

Run with `uv run python -m unittest discover -s backend/tests -t .`. Plain stdlib `unittest`, no
pytest — do not introduce a second framework for one file's convenience.

## Isolation

Tests set `JANA_DB` to a temporary path. A test that touches the real `data/jana.db`
corrupts a real learning history, and that history is not reproducible.

## What is worth testing here

Prefer tests that assert an **invariant** over tests that assert an output:

- Drop the derived tables, rebuild from the log, assert identical state. This is the
  test that protects the whole architecture.
- `UPDATE event` raises.
- No answer key appears in any browser payload.
- `domain` modules import nothing from `web` or `session`.

These catch a class of bug. A test asserting one exercise's exact wording catches a
typo and then breaks on every legitimate content change.

## When a test fails

**Read the assertion before changing anything.** A failing test has been correct more
often than the code in this repo, and at least once the reverse was true: an assertion
of `assertNotIn("a ", german)` matched inside `"Anna sucht"` and the *test* was wrong.
Decide which it is with evidence, then fix that one.

Never weaken an assertion to make a suite green. Deleting or loosening a test to
"unblock" is how the invariants above quietly stop being invariants.
