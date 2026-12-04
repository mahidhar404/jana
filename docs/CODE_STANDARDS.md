# Code standards

## General

1. Keep it simple, do not overcomplicate.
2. Comments only when necessary, and they say *why*, never *what*. The comment on
   `CLIP_MATCH_THRESHOLD` records the measurement that produced 0.95: that is the bar.
   No comment says "fixed", "new" or "updated"; git records that.
3. Be concise: a short README and no emojis.
4. IMPORTANT: avoid overly defensive code. Handle an exception only where there is
   something to do about it, and then say so. A failure is never swallowed: no
   `except Exception: pass`, no `return []` on error. A fallback the learner sees is
   labelled as one.
5. Use uv: always `uv run`, never `python3` or `pip`.
6. TypeScript: strict mode, never `any`.
7. Identifiers and comments are English. German appears only in learner-facing strings
   and domain terms (`Wortliste`, `Teil`, `Hören`).
   Python modules start with `from __future__ import annotations` and type every public
   function; pyright checks them.

## Structure

8. One way to do each thing.
   - The backend reaches a model only through `backend/agent_service.py`, one function
     per task.
   - Practice material is generated only through `backend/generation.py`.
   - Chroma is written only by `backend/store.py`. The event log goes through
     `events.append` (Chroma first); content goes through `store.put`; model calls
     through `store.append_model_call`. The SQL tables are a read model only.
   - The derived tables are written only by `project.py`.
   - The web app reaches the backend only through `web/src/lib/api.ts`.
9. Each module has one job, and its name says what it is.
   - A module uses another through what that module is for, and never borrows its
     private helpers. A helper two modules need goes in a module of its own.
   - No circular imports. Imports go at the top of the file.
   - Tests follow the same rules.
10. Write a literal once. A threshold, a path, a prompt contract or a message used in
    more than one place is named once, in the module that owns it. A number in a
    comparison is a named constant with the reason it has that value.
11. Use the framework's own way before writing your own: FastAPI dependencies
    (`Annotated`) and models, Pydantic for every model output, SQLite's own JSON
    functions to bind a list, `string.Template` for instructions.
12. A function does one job, with at most five parameters. Group what travels together
    into a dataclass (`Prompt`, `Scene`, `Format`, `ModuleAttempt`, `GrammarAttempt`).
13. When you extend code, bring it up to these standards first. Never copy a pattern
    they rule out. Change the module that exists rather than writing `foo_v2.py`
    beside it; if a file needs replacing, replace it.

## The invariants

These are not style. Breaking one is a bug even when the tests pass.

1. **History is append-only.** Chroma collections `events`, `memory`, `story_runs` and
   `model_calls` never replace or delete. The SQL `event` table mirrors that and its
   triggers still reject UPDATE/DELETE. A new kind of learner fact is a new event kind
   plus a clause in `project.py`, with a test that appends it, drops the derived
   tables, rebuilds and compares.
2. **Derived tables are written only by `project.py`** and rebuild from the log alone.
3. **No model call in scheduling or deterministic grading.** `core`, `fsrs`,
   `scheduler`, `grader` and `lexicon` make no network call and import no web, session or
   model module; they may read the SQL read model.
4. **No German reaches the learner unvalidated.** Everything generated passes the
   syllabus check. When a field is added to a generated shape, decide at once whether
   it is German or structure; if structure, add it to `agent.structured.STRUCTURAL_KEYS`
   in the same change. Forgetting gives a silent 100% fallback rate.
5. **The browser never receives the answer to a typed question.** Typed questions are
   marked on the server by id; `test_web.py` and `test_typed_answers.py` hold this for
   session questions, grammar drills and dictation of a recording. One exception stands
   until the server can speak: synthesised dictation (Hören Teil 3), whose text the
   browser needs in order to say it. It is listed in `docs/STATUS.md`.
6. **An instruction never contradicts the check that follows it.** An instruction that
   asks for English in a German field fails every call.

## The agent

14. Instructions give a task its goal, what it has to work from and what a good answer
    looks like. They do not script steps. Anything that must always happen is code.
15. Every task returns an `Answer`: the output, or the error and how many attempts it
    took. The caller decides what the learner sees, and a failed answer is never shown
    as a successful one.

## Tests

16. Tests never call a model or an embedder: `conftest.py` puts a stub model behind
    every task and makes the embedder unreachable. A test that needs replies queues them
    on the stub; one that needs vectors supplies a fake.
17. `conftest.py` points `JANA_DB` and `store.CHROMA_PATH` at temporary paths for every
    test. A test that touches `data/chroma/` or the archived SQLite corrupts real
    history; checks on the real data belong in `backend/audit.py`, which only reads.
18. Prefer a test that holds an invariant over one that pins an output. Read a failing
    assertion before changing anything; never loosen one to get a green run.

## Traps

- macOS filenames are NFD: normalise both sides with `config.fold()` before comparing.
- `str.casefold()` turns ß into ss: fold both sides or neither.
- Grammar attempts share the `attempt` kind but carry no `item_id`; `project.py`
  skips them in the item loop.
- A route named after a module shadows it. It has broken the app twice.
- The corpus subtitles are English machine ASR over German audio. Never ingest them.
- `data/` is never committed.
