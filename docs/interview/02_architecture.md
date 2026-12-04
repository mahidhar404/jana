# 2. The architecture

## 2.1 The shape in one picture

```
                         Browser (React 19, Vite, three.js stage)
                                     |  JSON over HTTP, 50 routes
                                     v
 +-----------------------------  backend/web.py  (FastAPI)  ------------------------------+
 |                                                                                        |
 |   Deterministic core (no network, no model)        Model-backed services              |
 |   ----------------------------------------        ---------------------------         |
 |   events.py    append-only log                    generation.py  the one route for    |
 |   project.py   log -> derived state                              generated German      |
 |   fsrs.py      the forgetting curve                bank.py        every exercise kept  |
 |   scheduler.py today's queue                       story.py       the 60-day episodes  |
 |   core.py      the session engine                  tutor.py       scheduled chat       |
 |   grader.py    answers against a key               explain.py     corrections          |
 |   lexicon.py   is this German in the syllabus?     teile.py, modules.py, grammar.py    |
 |                                                    memory.py      embeddings, search   |
 |                                                    audio.py       real recorded clips  |
 |                                                           |                            |
 |                                          backend/agent_service.py  (the one door)      |
 +-----------------------------------------------------------|----------------------------+
                                                             v
                     agent/  (knows nothing of backend/)
                     models.py      Ollama, DeepSeek, OpenRouter via the OpenAI SDK;
                                    Claude via the Anthropic SDK; Fallback chain
                     structured.py  ask(), ask_german(): schema, parse, check, retry
                     schemas.py     Pydantic output models
                     instructions/  prompts as markdown files, hashed
                     tasks.py       one function per task
                     stub.py        a fake model for tests
                                                             |
                      context/grammar_rules.toml  <----------+---- evals/  (cases, runner,
                      (the rule taxonomy, read by both)              scoring, report, gate)

                     SQLite (WAL) in data/jana.db: event log + derived + content tables
```

## 2.2 The packages and the direction of dependency

| Package | Owns | May import |
|---|---|---|
| `backend/` | The app: HTTP, the learner model, scheduling, grading, the story, exam formats, ingest | `agent`, `context` |
| `agent/` | Every model call: clients, schemas, instructions, the structured-call loop | `context` only. Never `backend` |
| `context/` | Knowledge both use: the grammar rule taxonomy | nothing |
| `evals/` | The eval harness | `agent`, `context`. Never `backend` |
| `web/` | The React app, built into `backend/static/app/` | talks to `backend` only over HTTP |

Two boundaries matter and are worth explaining:

1. **`agent/` knows nothing of `backend/`.** The agent layer is reusable and testable on
   its own: the eval harness runs the exact same `tasks.correct` the app runs, without
   starting the app or touching the learner's database. The coupling is a Protocol:
   `agent.structured.GermanCheck` describes what a syllabus check returns, and
   `backend.lexicon.Report` happens to satisfy it. The backend hands the agent a
   `Checker` (a function from text to a report); the agent never imports the lexicon.
2. **The deterministic core makes no network call.** `core.py`, `fsrs.py`,
   `scheduler.py`, `grader.py` and `lexicon.py` may read SQLite and nothing else. This is
   written down in `.claude/rules/python-core.md`, and a model call in any of them "is a
   defect regardless of how well it works". The reason is that two front ends (the web
   app and the terminal session in `backend/session.py`) share the same core, and the
   core has to be exact and testable.

**Interview line:** "The architecture is a deterministic core with a model at the edge.
The core decides; the model writes words. You can delete the agent package and the
scheduler, grader and learner model still work."

## 2.3 The three kinds of write

This is the rule that holds the data model together. Every table belongs to exactly one
kind, and each kind has exactly one writer:

| Kind | Tables | Who writes | Can it be dropped? |
|---|---|---|---|
| **Facts** | `event` | `events.append()` only | Never. Append-only by trigger |
| **Derived** | `item_state`, `grammar_state`, `confusion_edge` | `project.py` only | Always. Rebuilt from `event` |
| **Content** | `item`, `syllabus_token`, `grammar_point`, `sentence`, `clip`, `exercise`, `embedding`, `story_day`, `story_turn`, `story_vocab` | Ingest and generation | Re-derivable from the corpus or regenerable |

The rule in practice: if a route handler wants to `UPDATE item_state`, the change it
actually wants is a new event kind and a clause in the projector.

The append-only property is enforced in the database, not by convention:

```sql
CREATE TRIGGER IF NOT EXISTS event_immutable_update
BEFORE UPDATE ON event
BEGIN SELECT RAISE(ABORT, 'event log is append-only (D2)'); END;

CREATE TRIGGER IF NOT EXISTS event_immutable_delete
BEFORE DELETE ON event
BEGIN SELECT RAISE(ABORT, 'event log is append-only (D2)'); END;
```

And a Claude Code hook (`.claude/hooks/guard-bash.sh`) refuses shell commands that would
write to `event` directly. So the invariant is guarded at three levels: the database, the
code review rule, and the agent's tooling.

**Where the rule is bent (say this before you are asked):**

- `exercise.seen_count` and `last_seen_at` are learner state (what the learner has been
  shown) kept in a content table and updated in place by `bank.mark_seen`. They cannot be
  rebuilt from the log.
- `story_turn` holds what the learner typed (`learner_input`). That is a fact about the
  learner, and it lives outside the log. If `story_turn` were lost, the log could not
  replay the story. (Plan, Phase 5.)
- `session.ended_at` is updated in place. It duplicates the `session_ended` event, so
  nothing is lost, but there are two sources for one fact.

## 2.4 The tables

**Facts**

- `event(id, ts, kind, payload_json)`. Kinds (`events.KINDS`): `session_started`,
  `session_ended`, `item_introduced`, `exposure`, `attempt`, `grader_override`. An
  unknown kind is refused at append time. Payloads are JSON with sorted keys.

**Derived**

- `item_state(item_id, modality, stability, difficulty, due_at, rung, reps, lapses,
  last_seen_at)`, primary key `(item_id, modality)`. Modality is `text` or `audio`:
  the same word has a separate memory for reading and for hearing.
- `grammar_state(point_id, stability, difficulty, due_at, reps, lapses, last_seen_at)`.
- `confusion_edge(item_a, item_b, weight, last_observed_at)`. Declared and cleared on
  every rebuild, but never written: the interference-aware ordering it was meant for was
  never built. Dead schema; say so if asked.

**Content**

- `item`: word *senses*, not words. `laufen` (to run) and `laufen` (to be showing, of a
  film) are two items, because they are two things to learn. Unique on
  `(lemma, sense_gloss_en)`. Carries `gender` (constrained to der/die/das), `plural`,
  `cefr_level`, `principal_parts` for verbs, `source` and `gloss_source` for provenance.
  2,988 items in the live database.
- `syllabus_token`: every word form attested in the syllabus, with level.
- `grammar_point`: the grammar spine with `prerequisite_ids`.
- `sentence` with an FTS5 index: human-authored German sentences from the corpus, each
  traceable to a source file.
- `story_day`, `story_turn`, `story_vocab`: the episodes, their lines, and which items
  each day used.
- `exercise`: every generated task, with its full body as JSON, its Teil, its day, its
  grammar point and who generated it. 55 banked in the live database.
- `clip`: 4,938 cut recordings of real German with their transcripts.
- `embedding(kind, ref_id, text, model, dim, vector)`: float32 unit vectors as BLOBs,
  unique on `(kind, ref_id, model)`, so changing the embedding model is a re-index rather
  than a wipe. 7,914 vectors.
- `session`, `mock_exam`.

**Schema evolution.** SQLite has no `ADD COLUMN IF NOT EXISTS`, and `CREATE TABLE IF NOT
EXISTS` silently skips an existing table, so a column added to the schema string reaches
only new databases. `db.LATE_COLUMNS` lists every column added later, and `init_db` adds
any that are missing. This is a hand-rolled migration system. It works for one database;
it would not survive a team. (Alembic or numbered SQL migrations would be the grown-up
version; not needed yet.)

**Connections.** `db.connect()` sets `row_factory = sqlite3.Row`, `foreign_keys = ON` and
WAL mode, and opens with `check_same_thread=False`. The comment explains why that is safe:
FastAPI runs a sync dependency and the sync endpoint that uses it on different threadpool
threads, so the guard fails intermittently; one connection per request, never shared,
makes it safe. (A good interview detail: it shows you know why an "unsafe" flag is safe in
context.) `get_db` also runs `init_db` on every request, which is wasteful and is listed
in the known issues.

## 2.5 A request end to end: the learner types a German line in the story

1. The browser posts `{text, day}` to `POST /api/story/say`.
2. `web.py` opens a connection and calls `story.speak(conn, text, session_id, day)`.
3. `story.open_day` loads or creates today's `story_day` from the hand-written `ARC`.
4. `story.detect_language(text)` decides German or English with two regexes of marker
   words. German goes to `_check_learner`, English to `_render_learner`.
5. `_check_learner` calls `explain.correct(german)`, which calls
   `agent_service.correct`, which calls `agent.tasks.correct` with the authoring client:
   a `Fallback` over Claude, OpenRouter, DeepSeek and Ollama, in that order, for whichever
   keys are set.
6. `agent.structured.ask` builds the messages (instruction file plus the JSON schema
   appended to the system prompt), calls the client, and parses the reply into a
   `CorrectionResult` with Pydantic. A parse failure is a value (`Answer.error`), not an
   exception.
7. Back in `story.py`: the corrected sentence is checked with
   `lexicon.check(corrected, lexicon.build(conn))`. Only if it passes is the turn marked
   `validated`.
8. `_save_turn` writes the `story_turn` row and embeds it into `embedding` for later
   search.
9. `_log_production` credits each of today's target words the learner actually used:
   an `attempt` event at rung 3 (they wrote German) or rung 2 (they wrote English and read
   the German back), correct if there were no errors.
10. The response returns at once. The browser shows the line, then calls
    `POST /api/story/reply` for the other character's answer. That second call runs
    `_npc_turn`, which uses `ask_german` with the syllabus check and up to two retries.

Two things to notice, and to say: the learner's line comes back before the reply is
generated (a latency decision for a pedagogical reason), and step 9 is how conversation
becomes spaced repetition: the scheduler hands the story its due words, and producing
one in conversation is logged as a review.

What is missing in that path: no record of the model call is kept (latency, tokens,
which provider in the fallback chain answered, how many retries), and step 7 calls
`lexicon.build(conn)`, which reads the whole syllabus from SQLite, on every line.

## 2.6 The stack, and the reason for each choice

| Layer | Choice | The reason, in one line |
|---|---|---|
| Language | Python 3.13 | The ML ecosystem; 3.13 because it is the installed interpreter and the target ruff and pyright check against (`docs/DECISIONS.md`); the `def f[T]()` generics in `structured.py` need 3.12+ |
| Packaging | uv | Fast, lockfile, one tool for venv and scripts |
| Web | FastAPI | Typed request models, OpenAPI for free, sync endpoints on a threadpool |
| Database | SQLite in WAL mode | One learner, one file, one backup, one transaction boundary; no server to run |
| Search | Exact cosine in numpy over vectors in SQLite | 7,914 vectors is milliseconds; a vector DB would be a second store to keep consistent |
| Keyword search | SQLite FTS5 | Already in the database |
| Validation | Pydantic v2 | Schemas for model outputs, and JSON schema generated from them |
| Model access | OpenAI SDK for OpenAI-compatible endpoints; Anthropic SDK for Claude | One adapter for three providers; the native SDK where the native features matter |
| Local model | Ollama, `gemma4:12b-mlx`, reasoning off | Runs on an M5 Pro with 24 GB; reasoning off is 8x faster and stopped JSON being cut off |
| Embeddings | `nomic-embed-text` via Ollama, 768 dimensions | Local, free, good enough; a German-tuned encoder is a measured option, not a default |
| Speech | whisper.cpp offline for clip alignment; the browser's Web Speech API live | No ffmpeg or whisper in the request path |
| Front end | React 19, Vite 6, TypeScript 7, zustand, motion, three.js via react-three-fiber | A stage for the story scene; zustand for a small store |
| Checks | ruff, pyright, pytest with 80% coverage floor, tsc, vite build | Run by lefthook before every commit |
| Agent framework | None | Every task is one structured call with a check; nothing needs a planner (decision recorded) |

**Why no agent framework** (a likely question): every model task in Jana is "one call,
one schema, a deterministic check, maybe a retry". There is no task where the model
chooses tools or plans steps. A framework would add an abstraction over a twenty-line
loop (`ask_german`) and hide the retry and the check, which are the parts that matter.
The decision is recorded in `docs/DECISIONS.md`, with the condition that would reopen it:
a task that genuinely needs the model to choose its next step.

**Why SQLite and not Postgres:** one learner, local, no concurrent writers. The
embedding table is shaped the way pgvector wants (`kind, ref_id, model, dim, vector`),
and `memory.py` states the threshold for moving: past roughly 100,000 vectors, or the
first time a second process needs concurrent writes.

## 2.7 The front end, briefly

The React app in `web/src/` is organised by feature (`features/episode`, `vocab`,
`grammar`, `exam`, `journey`, `codex`, `me`, `shell`, `day`), with a typed API client in
`lib/api.ts`, user-facing strings in `lib/copy.ts`, and a zustand store in
`app/store.ts`. The story scene is a three.js stage (`Episode3D.tsx`, `Stage3D.tsx`,
`rig/`, `beats/`). FastAPI serves the **built** bundle from `backend/static/app/`, so a
change in `web/src/` does not appear until `npm run check:web` has run. Chapter 8 has
the detail and its bugs.

## 2.8 How to draw it on a whiteboard

Draw four boxes left to right: **Browser**, **FastAPI**, **Core** and **Agent**, with
**SQLite** underneath. Then add three labels:

1. On the Core: "deterministic, no network: scheduling, grading, the vocabulary check".
2. On the arrow from the backend into the Agent: "one door: `agent_service`; every
   German output passes `lexicon.check`".
3. On SQLite: "the event log is the truth; item_state is a cache of it".

Then say what you would add next: a `model_call` table beside the event log, written by a
`telemetry.py` that wraps every `Generation`, and a `surfaces.py` that lists exactly which
core functions the CLI and the MCP server may call.
