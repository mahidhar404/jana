# Tech stack

Python 3.13 with uv, never bare pip. Node 24 for the web app and the checks. The reasons
for each choice, and what would change it, are in `docs/DECISIONS.md`.

## `backend/`

- **Chroma is the store (plan v2, 4 December 2026).** `store.py` is the one module that
  writes the Chroma workspace in `data/chroma/`. Content collections are
  insert-or-replace: words, lexicon, clips, grammar, exercises and story. History
  collections are insert-only: events, memory, story_runs and model_calls. `migrate_chroma.py` copied
  the old SQLite database, which is archived in `data/archive/`.
- **The read model.** `readmodel.py` builds a SQL copy of Chroma when a process first
  connects (`db.connect()`, in the temp folder, deleted at exit). It replays the event
  log into progress and the story tables (`project.py`). Every write goes to Chroma
  first: `events.append`, `bank.save`, `audio.save`. The ingest jobs push their content
  back with `readmodel.publish`.
- FastAPI in `web.py`, with one `Db` dependency that opens and closes a connection per
  request. Routes are named `*_route` or by verb, never after a module they use.
  FastAPI serves the built web app from `backend/static/app/`.
- The read model through `db.connect()`, which sets row factories, WAL and foreign keys.
  Its `event` table mirrors Chroma's `events` and is append-only, enforced by triggers. `project.py`
  alone writes the derived tables (`item_state`, `grammar_state`, `confusion_edge`),
  which drop and rebuild from the log at any time.
- FSRS-5 in `fsrs.py`; `scheduler.py` picks what to study; `core.py` runs a session and
  does no I/O, which is why the browser and the terminal (`session.py`) share it.
- `grader.py` grades typed answers with no model: normalisation, umlaut folding,
  separable verbs, one-letter-off notes.
- `lexicon.py` is the syllabus check: the permitted forms of the Wortliste and the
  course glossaries, with the morphology to accept inflections and compounds.
  `wordlookup.py` turns a surface form into its dictionary entry.
- `agent_service.py` is the one module that reaches `agent/`. It supplies the syllabus
  check, routes German the learner learns from to the authoring model, and lets a test
  put a stub model behind every task with `use()`.
- `generation.py` is the one way practice material is generated: the words it is built
  around, the scene it is set in, and the call through `agent_service`.
- `modules.py` (Lesen, Hören, Schreiben, Sprechen), `teile.py` (the other seven Teile),
  `grammar.py`, `story.py` and `tutor.py` build on it. `bank.py` keeps every generated
  exercise; `prefetch.py` fills the bank ahead of time.
- `memory.py` searches Chroma by meaning: words, clips, exercises, the learner's own
  story lines (events) and everything from before the reset (`memory`). Every record is
  embedded with nomic-embed-text when it is written, so nothing is indexed afterwards.
- The story: `storyplan.py` holds the hand-written spine and reads the plan from
  Chroma; `storyline.py` writes, judges and improves the sixty days with DeepSeek
  (`python -m backend.storyline build|improve|report`); `story.py` plays a day.
- `audio.py` serves whisper-aligned recordings of real German; `ingest/clips.py` makes
  them with ffmpeg and whisper.cpp.
- `ingest/` reads the corpus once: Wortliste PDFs, course glossaries, grammar lessons.
  Every row it writes carries the source file it came from.

## `agent/`

- `models.py`: the `ModelClient` protocol and its adapter, for two models only.
  - DeepSeek (remote) and Gemma (`mlx_lm.server` on this Mac, port 8081) both use the
    OpenAI SDK against their OpenAI-compatible endpoints.
  - `Fallback` tries DeepSeek, then Gemma, for every task.
  - An adapter returns a failure as a `Generation` with an `error`; it never raises.
- `schemas.py`: a Pydantic model for every output, made strict for providers that
  enforce a schema.
- `instructions/*.md`: one instruction per task, as goals, rendered with
  `string.Template` and identified by a hash of their text.
- `structured.py`: `ask` for one schema-checked answer, `ask_german` for German that
  must pass a check, retried with the words that failed.
- `tasks.py`: one function per task.
- `stub.py`: the stub model every test uses.
- `embeddings.py`: embeddings from Ollama (`nomic-embed-text`, 768 dimensions). Ollama
  now serves only embeddings.

`agent/` imports nothing from `backend/` or `evals/`; only `models.py` and
`embeddings.py` import a model SDK. Tests in `agent/tests/test_boundaries.py` hold this.

## `train/`

Fine-tuning Gemma into a German instructor with `mlx-lm` (LoRA on a 4-bit base):
`base_model.py` converts Ollama's copy without a download, `dataset.py` builds the
instruction set from Chroma with DeepSeek as the teacher, `run.py` trains, `gate.py`
keeps an adapter only if the evals score it no worse than the base.

## `context/`

`grammar_rules.toml`, the rule taxonomy, read with `tomllib` and used by the
correction instruction and by the eval cases' validation.

## `evals/`

`cases/*.jsonl` (Mahi's), `scoring.py`, `runner.py`, `report.py`, `gate.py`, `baselines/`
and `runs/` (not in git). `uv run -m evals` runs, baselines, gates and checks.
`bakeoff.py` measures how often a model's German stays in the syllabus.

## `web/`

Vite, React 19 and TypeScript in strict mode; three.js through react-three-fiber for the
journey; motion for animation; zustand for UI state. Server state is fetched, never
mirrored. All interface strings are in `src/lib/copy.ts`.

## Checks

ruff (format and lint), pyright, pytest with pytest-cov at 80%, tsc and the Vite build,
all through `npm run check`; lefthook runs it before every commit.
