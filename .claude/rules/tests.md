---
paths:
  - "**/tests/**"
  - "conftest.py"
---

# Tests in this project

`uv run pytest path/to/test_file.py --no-cov` while working; `npm run check` before a
commit, which holds coverage at 80% with nothing excluded. Some older files use
`unittest.TestCase` classes; pytest runs them, and new tests are plain pytest functions
with fixtures.

## Isolation

- Tests set `JANA_DB` and `store.CHROMA_PATH` to temporary paths. A test that touches
  the real `data/chroma/` (or the archived SQLite) corrupts a real learning history,
  and that history is not reproducible.
- Tests never call a model or an embedder. `conftest.py` puts the stub model behind
  `agent_service` and turns the embedder off; a test that needs a model's answer gives
  the stub that answer.
- Tests never read the corpus or `.env`. A test that needs course material writes the
  few rows it needs inline.

## What is worth testing here

Prefer tests that assert an **invariant** over tests that assert an output:

- Drop the derived tables, rebuild from the log, assert identical state. This is the
  test that protects the whole architecture.
- `UPDATE event` raises.
- No answer key appears in any browser payload.
- `agent/` imports nothing from `backend/`; the pure modules import nothing from `web`
  or `session`.

These catch a class of bug. A test asserting one exercise's exact wording catches a
typo and then breaks on every legitimate content change.

## When a test fails

**Read the assertion before changing anything.** A failing test has been correct more
often than the code in this repo, and at least once the reverse was true: an assertion
of `assertNotIn("a ", german)` matched inside `"Anna sucht"` and the *test* was wrong.
Decide which it is with evidence, then fix that one.

Never weaken an assertion to make a suite green. Deleting or loosening a test to
"unblock" is how the invariants above quietly stop being invariants.
