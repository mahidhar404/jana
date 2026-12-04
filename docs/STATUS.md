# Status

4 December 2026. Chroma is the store. DeepSeek writes the German; Gemma on this Mac
is the fallback. The sixty-day story is written and exported. Local LoRA is stopped.

## Run it

```bash
uv sync && npm install                 # everything, and the pre-commit hook
ollama serve                           # embeddings only: nomic-embed-text
npm run gemma:base                     # optional local fallback, port 8081
npm run dev                            # the app on http://127.0.0.1:8420
uv run jana                            # the same session in the terminal
npm run check                          # ruff, pyright, pytest ≥80%, web tsc+build
```

`.env` holds `DEEPSEEK_API_KEY` and is never committed. DeepSeek is tried first;
Gemma (`mlx_lm.server`, `npm run gemma` or `npm run gemma:base`) answers when
DeepSeek fails or the key is missing. `/api/health` reports both. Ollama is not
a generation model any more.

FastAPI serves the built web app from `backend/static/app/`. After a change in
`web/src/`, `npm run check:web` rebuilds it; `cd web && npm run dev` serves it
with hot reload on 5180.

## Where things live

| | |
|---|---|
| Store | `data/chroma/` via `backend/store.py`. Not in git |
| History | `events`, `memory`, `story_runs`, `model_calls` — append-only |
| Content | words, lexicon, clips, grammar, exercises, story — insert or replace |
| Read model | a temporary SQL file built from Chroma at the first `db.connect()`, deleted at exit |
| Models | DeepSeek, then Gemma. Claude and OpenRouter are gone |
| Story | 60 days in Chroma and in `context/story.md` |
| Training | `train/` is ready. No adapter has been kept. Do not start LoRA on this Mac unless Mahi asks |

`model_calls` records calls that go through `authoring()` (the live app, the
judge, the comparison) and the workshop's `write_day` tool rounds.
`tool_client()` installs the same recorder when it builds the live DeepSeek
client. `use(stub)` clears that recorder: a test fixture is not DeepSeek output
and must not enter the training log.

Ignored, and not to be committed: `.env`, `data/chroma/`, `data/models/`,
`data/train/`, `data/story_build*.log`, `evals/runs/`.

## The story

`uv run python -m backend.storyline export` writes `context/story.md`.
`uv run python -m backend.storyline report` prints the scores.
`uv run python -m backend.storyline improve --from N --to M` reruns a range.

The spine is code (`backend/storyplan.py`). The bible and the days are DeepSeek's,
kept only when the vocabulary check passes and the judge prefers the new version.
Day titles go through that same check. **Keep `378216d`** (Yogesh, `ff50ebb`):
days 6, 36, 3 and 35 replaced; mean 0.8069 → 0.8096; day 6 in `context/story.md`
is score 0.775, version 3. That commit is an ancestor of tip `478f511`. A
revert or another `improve` waits for Mahi. The team does not start either.

## Codex

`GET /api/codex` returns the bible cast, the places, and one row per day.
`journey.codex` unlocks a person or place when a written plan exists for their
first day, including a day the learner has not played (`478f511`). The People
and Places tabs list that roster under "All 60 days"
(`web/src/features/codex/Codex.tsx`). A cast entry whose day is not written
still shows as `???`. Journey still hides future missions. Whether the learner
should see unplayed days is open; the code on the tip already shows them.

## The evals

```bash
uv run -m evals check
uv run -m evals run --model deepseek --k 5          # or --model gemma
uv run -m evals gate evals/runs/<stamp>.json
uv run -m evals baseline evals/runs/<stamp>.json    # ask first; writes a committed baseline
uv run -m evals.bakeoff --provider deepseek         # or gemma
```

Runs land in `evals/runs/`, which is gitignored.

**Committed baseline:** `evals/baselines/ollama-gemma4-12b-mlx.json`, commit 71adb25.

- 10 cases, k=5: 45 of 50 attempts pass (90%).
- Schema validity is 100%; mean latency is about 1.25 s.
- All five failures are `prep-002`.

**DeepSeek, measured 4 December, not promoted.**
`evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json`, k=5, commit
`4f8bb39` with a dirty tree. 48 of 50 attempts pass (96%). Schema validity is
100%. Mean latency is 891 ms. Both failures are `prep-002`: the sentence
"Ich gehe zur Schule." is the expected German, tagged `PREP_CONTRACTION` where
the case wants `PREP_DAT_FIXED`. `evals gate` has no DeepSeek baseline file.
The ten cases are still unverified drafts, so this run was not committed as a
baseline.

## Rebuild the data

`data/` is not in git. The persistent store is `data/chroma/`. A process builds
its SQL read model from that and deletes it on exit.

```bash
uv run python -m backend.ingest                 # corpus into the read model, then publish to Chroma
uv run python -m backend.migrate_chroma         # one-shot copy from an old data/jana.db
uv run python -m backend.project rebuild        # re-derive progress from the event log
uv run python -m backend.storyline export       # context/story.md
```

The pre-reset SQLite file, if kept, is
`data/archive/jana-before-reset-2026-12-04.db`.

## What is built

- **Learner model.** Event log in Chroma, FSRS, scheduler, session engine. The
  read model is how the app joins and counts. Browser and terminal share it.
- **Practice.** The 60-day story. Flashcards and drills. The grammar spine.
  All fifteen exam Teile. The scheduled tutor. Whisper-aligned clips for Hören.
- **Agent.** DeepSeek and Gemma only, schemas, instruction files, a stub model.
  The backend reaches them only through `backend/agent_service.py`. The story
  agent (`agent/storyteller.py`) researches with tools, then submits.
- **Checks.** Last full `npm run check` written down: ruff and pyright clean,
  330 tests, coverage 83.93%, nothing excluded, eight vitest cases (failed
  episode send, failed flashcard grade, failed loads), production bundle built.
  That figure is from the load-failure commit (`c050afe` / the DONE note the
  same day). `478f511` changed Codex and `backend/tests/test_journey.py`. This
  handoff did not re-run the suite. Lefthook runs `npm run check` before a
  commit that touches Python or `web/`.
- **Answers stay on the server** for typed questions: session questions, the
  grammar drills, and dictation of a real recording.

## Open now

Team split, priorities, and file zones: `docs/HANDOFF.md`.

- Story keep of `378216d` is the recorded decision (Yogesh, `ff50ebb`). Tip
  `478f511` includes it. A revert, another `improve`, and a fresh read of
  `context/story.md` stay with Mahi.
- Codex on this tip lists all sixty days and unlocks people and places when
  the day is written, including days the learner has not played.
- The ten correction cases are still `verified: false`. A DeepSeek baseline
  waits until Mahi marks them verified (BRIEF §5). The existing k=5 run is
  also dirty (`4f8bb39`), so `evals baseline` refuses it until a clean rerun
  after verification. Automation today: `evals check` →
  `grammar_core.jsonl: 10 cases, 0 verified`; both DeepSeek failures are
  `prep-002` sentence OK, rule id `PREP_CONTRACTION` vs case `PREP_DAT_FIXED`.
- Local LoRA stays stopped. It was not started on this tip.
- Cursor's work is all on `main` and its branches, worktrees and stashes are gone
  (`docs/review/QA_CHANGES.md` row 8). The `teile`, `modules` and `grammar`
  prompts changed with it and the evals have not been run on them.

## Open questions for Mahi

- **The exam date.** `backend/db.py` says 7 January 2027, and the recall forecast uses
  it. The brief of 30 October says late December 2026. Which is right?
- **The `OTHER` rule** in `context/grammar_rules.toml` was added by Claude for errors
  outside the taxonomy. It needs your approval.
- **`prep-002`.** "Ich gehe zu die Schule." Gemma and DeepSeek correct it to "zur Schule"
  and tag PREP_CONTRACTION; the case expects PREP_DAT_FIXED. Both readings are defensible.
  The label is your call. Confidence in the German: high that "zur Schule" is right.
- **The scorer.** `evals/scoring.py` was drafted by Claude. Review it before any case is
  marked verified.
- **The cases.** All ten were drafted by Claude. The brief asks for 50 of your own.

## Earlier review, not re-checked after the rebuild

These were raised before 4 December. They are listed so they are not forgotten.
They were not all re-tested against the Chroma store.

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
