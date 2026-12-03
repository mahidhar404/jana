# Status

## Run it

```bash
uv sync && npm install            # everything, and the pre-commit hook
npm run dev                       # the app on http://127.0.0.1:8420
uv run jana                       # the same session in the terminal
npm run check                     # every check
```

The app needs `ollama serve` with `gemma4:12b-mlx` and `nomic-embed-text` pulled. A
remote model authors the German the learner learns from when its key is in `.env`
(`ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY` or `DEEPSEEK_API_KEY`, tried in that order);
without one, Ollama does it. `/api/health` says which is in use.

FastAPI serves the built web app. After a change in `web/src/`, `npm run check:web`
rebuilds it; `cd web && npm run dev` serves it with hot reload on 5180.

## The evals

```bash
uv run -m evals check                                # validate the case files
uv run -m evals run --model ollama --k 5             # writes evals/runs/<stamp>.json and .md
uv run -m evals gate evals/runs/<stamp>.json         # compare with the baseline
uv run -m evals baseline evals/runs/<stamp>.json     # commit a new baseline (ask first)
uv run -m evals.bakeoff --provider ollama            # syllabus conformance of a model
```

**Baseline:** `gemma4:12b-mlx` on Ollama, commit 71adb25.

- 10 cases, k=5: 45 of 50 attempts pass (90%).
- Schema validity is 100%; mean latency is about 1.25 s.
- All five failures are `prep-002`.

All ten cases are drafted and unverified, so the gate has nothing to gate yet and says so.

## Rebuild the data

`data/` is not in git. A fresh clone rebuilds it from the corpus, in this order:

```bash
uv run python -m backend.ingest              # glossaries and the Goethe Wortlisten
uv run python -m backend.ingest.glosses      # English for every item
uv run python -m backend.ingest.lemmas       # adjectives and adverbs the parsers missed
uv run python -m backend.ingest.audit_vocab  # strike names and numbers from the harvest
uv run python -m backend.ingest.grammar      # the grammar spine, linked to course lessons
uv run python -m backend.project rebuild     # re-derive the learner model from the log
uv run python -m backend.memory index        # embed anything not yet embedded
uv run python -m backend.prefetch --want 4   # fill the exercise bank
uv run python -m backend.ingest.clips --exam # Goethe listening audio into clips
uv run python -m backend.audit               # read-only checks on the real data
```

## What is built

- **Learner model.** Event log, projection, FSRS, scheduler, session engine. Browser and
  terminal front ends share it.
- **Practice.**
  - The 60-day story with generated, syllabus-checked dialogue.
  - Flashcards and drills.
  - The grammar spine in four drill shapes.
  - All fifteen exam Teile.
  - The scheduled tutor.
  - 4,938 whisper-aligned clips of real German for Hören.
- **Agent layer.**
  - `agent/`: adapters for Ollama, Claude, DeepSeek and OpenRouter.
  - A schema for every output, instructions as files, and a stub model.
  - Reached only through `backend/agent_service.py`.
- **Eval harness** for the correction task: cases, scoring, runner, report, baseline,
  gate.
- **Checks.**
  - ruff and pyright are clean under the course's rule set.
  - 265 tests pass, with coverage at 84.4% and nothing excluded. Every test runs on a
    temporary database, a stub model and no embedder, and none needs the corpus.
  - The web app type-checks and builds.
  - lefthook runs the checks before every commit; a Claude Code hook refuses
    `--no-verify`.
- **Answers stay on the server** for every typed question: session questions, the four
  grammar drills and dictation of a real recording. Each is marked by id.

## Open questions for Mahi

- **The exam date.** `backend/db.py` says 7 January 2027, and the recall forecast uses
  it. The brief of 30 October says late December 2026. Which is right?
- **The `OTHER` rule** in `context/grammar_rules.toml` was added by Claude for errors
  outside the taxonomy. It needs your approval.
- **`prep-002`.** "Ich gehe zu die Schule." Gemma corrects it to "zur Schule" and tags
  PREP_CONTRACTION; the case expects PREP_DAT_FIXED. Both readings are defensible. The
  label is your call. Confidence in the German: high that "zur Schule" is right.
- **The scorer.** `evals/scoring.py` was drafted by Claude. Review it before any case is
  marked verified.
- **The cases.** All ten were drafted by Claude. The brief asks for 50 of your own.

## Known issues

The fresh-subagent review of this branch raised these; they are not yet fixed.

**Learner-facing**

- Choice questions in Lesen and Hören carry their answers, by design, and are marked in
  the browser. `/api/lesen/answer` and `/api/hoeren/answer` trust the `reference` the
  client sends, so the `correct` they log could be forged.
- Synthesised dictation (Hören Teil 3) sends its text to the browser, because the
  browser speaks it. It needs server-side speech to hold the answer back.
- The tutor's `correction` and the story's correction notes mix the German fix with
  English, and are not checked against the syllabus.
- The 10 grammar drills banked before their answers were checked were validated
  without them. New drills check every answer.
- A Schreiben or Sprechen grade whose rewrite fails the syllabus check is dropped
  whole, scores and feedback included, after up to three remote calls. Only the
  rewrite should be held back.
- A German line with real errors whose correction fails the check is shown as "Not
  yet checked" and not logged as an attempt, so that retrieval signal is lost.
- Lesen and Hören Teil 1 and 3 fall back to the Teil 2 generator, and the result keeps
  the requested Teil's label.
- Sentence extraction from the Wortliste is off: the PDF is two-column and the
  extractor interleaves the columns. It needs positional extraction.
- Sprechen grades a browser transcript, so its score is indicative.
- The `.waiting` indicator in `web/src/styles.css` uses der-blue as a UI accent, which
  BRAND reserves for grammatical gender.

**Code**

- The exercise, task and grammar-drill prompts in `backend/modules.py`, `teile.py` and
  `grammar.py` are still inline strings that script steps. They should move to
  `agent/instructions/`, with schemas instead of free-form JSON.
- `agent_service.label_words` returns `{}` when the model fails, and
  `generation.Generated` carries no error. The offline jobs count the misses but do not
  say why.
- Literals written more than once: the placeholder-gloss marker `[` in five modules,
  `86400.0` in `project.py`, the Ollama URL in two agent modules, a few unnamed limits.
- `project.py` repeats its FSRS update for items and grammar; `MAX_RUNG_TEXT = 4`
  disagrees with its comment, which says rungs 1 to 3.
- `get_db` runs `init_db` on every request. `SelfGrade.grade` is clamped by hand where
  a Pydantic `Field(ge=1, le=4)` would do. `events.replay` builds placeholders by hand.
- `web.py` calls `agent_service.explain_sentence` directly; `explain.py` owns
  explanations.
- Some tests call private helpers or insert into `item_state` directly, and one asserts
  a wall-clock p99 inside the unit suite.
- Exercise embeddings are written but nothing searches them, and
  `memory.related_vocabulary` has no caller outside the tests.
- `agent.models.load_dotenv` sets any key in `.env`, and `db.connect` reads `JANA_DB`
  on every call, so a `JANA_DB` line in `.env` would move the app to another database
  after the first model call. `.env.example` says not to; the code does not stop it.
- `agent/instructions/tutor.md` tells the model the exam is in late December 2026, which
  is the open question above.
- The brief's Stage 2 names spaCy for the level check. `backend/lexicon.py` does it with
  the Wortliste and its own morphology instead, and that choice is not yet in
  `docs/DECISIONS.md`.
- The MCP server of Stage 4 is not built.

**For Mahi to decide**

- `.claude/settings.json` allows `uv run python -m backend:*` without asking. That
  covers `backend.prefetch` and the gloss, lemma and vocabulary jobs, which call the
  paid remote model. It also allows any `sqlite3 data/jana.db` command. The review
  suggests narrowing both; a change to permissions is yours to make.
