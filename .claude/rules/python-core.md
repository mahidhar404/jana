---
paths:
  - "backend/**/*.py"
---

# Working in the Python core

## Database access

Chroma (`backend/store.py`) is the store. The SQL tables are a read model that
`db.connect()` builds from Chroma at the first connect of each process and deletes at
exit (`backend/readmodel.py`). Write to Chroma first (`events.append`, `bank.save`,
`audio.save`, `store.put`), then mirror into the read model; a write only to SQL is lost
at the next start.

Read through a `sqlite3.Connection` from `db.connect()`. It sets `row_factory`, WAL,
and foreign keys — a raw `sqlite3.connect()` misses all three and produces tuples
where the codebase expects `row["column"]`.

Writes divide into exactly three kinds, and mixing them is the bug:

| Kind | Who may write | Table |
|---|---|---|
| **Facts** | `events.append()` only (Chroma `events`, then the read model) | `event` |
| **Derived** | `project.py` only | `item_state`, `grammar_state`, `confusion_edge`, and the story and session tables (`story_day`, `story_turn`, `story_vocab`, `session`), projected from events |
| **Content** | ingest and generation, through `store.put` | `item`, `syllabus_token`, `clip`, `grammar_point`, `exercise` |

If you find yourself wanting to `UPDATE item_state` from a route handler, the change
you actually want is a new event kind plus a projector clause. That is not a
workaround — it is the design, and it is what makes the November replay possible.

## Adding an event kind

1. Add the string to `events.KINDS` — unknown kinds are rejected at append time.
2. Handle it in `project.py` if it changes learner state.
3. Add a test that appends one, drops the derived tables, rebuilds, and asserts the
   state matches. **A new event kind without a projector test is incomplete work.**

Never rename or repurpose an existing kind. Old rows keep the old meaning forever,
and the log is the one thing that cannot be migrated away from.

## Failure handling

Fail loudly. A caught exception that returns `[]` or `None` produces a downstream
confident-wrong-answer, which is this project's most expensive bug class.

Where a fallback is genuinely correct — a missing clip falling back to synthesis —
it gets a comment saying why, and the fallback path is visible to the user rather
than silent.

## Module boundaries

`core.py`, `fsrs.py`, `scheduler.py`, `grader.py` and `lexicon.py` are the reason two
front ends exist. They make **no network call** and must not import `web`, `session`,
`agent_service` or any HTTP module; reading SQLite is allowed. A model call in any of
them is a defect regardless of how well it works.
