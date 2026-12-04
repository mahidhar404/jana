# Team handoff — 4 December 2026

Tip: `478f511` (`Show all sixty story days on Codex people and places`),
same commit as `origin/main`. Repo: `mahidhar404/jana`.

Five people are in parallel. This file is the split. Mahi still directs
judgement. The project manager owns this doc, `docs/PLAN.md`, and
`docs/STATUS.md`.

## What is done

Chroma is the store. DeepSeek writes the German. Gemma on this Mac is the
fallback and is not fine-tuned. The sixty-day story is written, judged, and
exported to `context/story.md`. The screens sit on that store.

| Landed | Commit | What |
|---|---|---|
| Chroma store, read model, migration | through `c0474e2` | `backend/store.py`, `readmodel.py`, `migrate_chroma.py`. History is append-only in Python: `events`, `memory`, `story_runs`, `model_calls` |
| DeepSeek + Gemma only | Step 2 | Claude and OpenRouter are gone. Gemma is the fallback |
| Sixty-day story | `378216d` and earlier | Mean judge score 0.8096. Weakest days now 37, 2, 44, 1, 29. Days 6, 36, 3, 35 were the last champions replaced |
| Recorded keep of that story | `ff50ebb` | Yogesh kept `378216d`. It is an ancestor of the tip |
| Workshop calls in `model_calls` | `c3c921e` | `tool_client()` installs the recorder. A test stub does not record |
| Failed send / failed grade stay on screen | `c3c921e` | Episode draft clears only after `api.speak` succeeds. A failed flashcard grade stays on that card |
| Strict NPC names + failed loads | `c050afe` | A capitalised word outside the cast and the places counts as vocabulary. Exam, Me, Shell, Journey, the day, Codex, Flashcards, and Grammar show a failed load and a retry |
| Codex roster | `478f511` | "All 60 days" on People and Places. A person or place unlocks when their day is written, including a day the learner has not played |
| Day titles through the lexicon | `e6738fb` | `title_de` is checked before a day is stored |
| Gemma 4 12B kept, nothing downloaded | Step 6 | EuroEval check on 4 December. Training code in `train/` is ready. No adapter has been kept |
| Correction baseline that is actually committed | `71adb25` | `evals/baselines/ollama-gemma4-12b-mlx.json`. Gemma, 45/50 at k=5 (90%). All five misses are `prep-002` |

Last full `npm run check` written down: 330 tests, coverage 83.93%, eight
vitest cases, web build. That number is from the load-failure work
(`c050afe` and the note in `docs/DONE.md`). `478f511` changed Codex and
`backend/tests/test_journey.py`. This handoff did not re-run the suite.

Ship review: `docs/review/SHIP_REVIEW_2026-12-04.md` (pass with findings).
Its "falsely ticked" section is historical. The same-day follow-ups and the
note at the bottom say what later commits closed.

## Mahi only

Nobody else decides these, edits the files that would decide them, or runs
the commands that would publish them.

1. **Keep or revert `378216d`.** The recorded decision on `ff50ebb` is
   **keep**. Days 6, 36, 3, and 35 stay. Mean 0.8096. A revert is Mahi's.
   `uv run python -m backend.storyline improve` stays unused until Mahi asks.
   `context/story.md` stays as exported.
2. **Story review.** The PLAN box records the keep above. A fresh read of
   the spine, the judge rubric, and `context/story.md` is still Mahi's if
   he wants to overrule that keep. The team does not rewrite days, the bible,
   or the rubric to "improve quality" in parallel.
3. **DeepSeek ten-case promotion.** All ten lines in
   `evals/cases/grammar_core.jsonl` are `verified: false` (BRIEF §5: unverified
   cases are not a regression gate). The measured run
   `evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json` is k=5,
   48/50 (96%), schema validity 100%, mean latency 891 ms, commit `4f8bb39`
   with a dirty tree, so `evals baseline` refuses it. Both misses are
   `prep-002`: input `Ich gehe zu die Schule.`, expected German includes
   `Ich gehe zur Schule.`, the model returns that sentence and tags
   `PREP_CONTRACTION`, the case's `rule_id` is `PREP_DAT_FIXED`. Mahi labels
   the rule, reviews `evals/scoring.py`, and only then may mark cases
   verified. After that, a clean `uv run -m evals run --model deepseek --k 5`,
   then `uv run -m evals baseline …`. The committed baseline stays the Gemma
   file until that happens.

Also Mahi's, already listed in `docs/STATUS.md`, and not for the team to
close: the exam date (7 January 2027 in `backend/db.py` versus late December
2026 in the brief and `agent/instructions/tutor.md`), the `OTHER` rule in
`context/grammar_rules.toml`, and whether `.claude/settings.json` should
narrow the unattended `uv` and `sqlite3` allows. The brief asks for 50 cases
of Mahi's own. These ten were drafted and stay drafts.

## LoRA

Skipped. Mahi stopped local training on 4 December: the GPU sat at 99% for
13 minutes and had not reached step 25 of 4,804. Decision already recorded:
no fine-tune for now, keep Gemma 4 12B, download nothing.

`train/dataset.py`, `train/gate.py`, and `train/nightly.py` stay in the tree.
Do not start a training pass, a nightly job, or an adapter promotion. There
is no adapter to compare with DeepSeek. The "words are 60% of v1" rebalance
waits until an adapter exists, which waits until Mahi asks.

## Open risks

Still true on `478f511`. Owners are in the priority lists below.

- **Locked days can be opened by the API.** `GET /api/story?day=N` calls
  `story.open_day`, which appends `day_opened` for any day. The map disables
  the node. The event is still in the log.
- **Lesen and Hören trust the client.** `/api/lesen/answer` and
  `/api/hoeren/answer` set `correct` from `payload.reference` sent by the
  browser. A forged reference forges the logged result. Choice items also
  carry their answers in the client, by design.
- **Codex shows the unplayed arc.** Journey hides future missions. Codex
  lists every written day's people and place as soon as the plan exists.
  With all 60 days written, the roster is the whole romance through the
  wedding. The unit test covers the unlock rule. The running app was not
  re-checked for this commit in the handoff pass.
- **Bible German is unchecked.** `agent/tasks.py` `story_bible` uses `ask`,
  so place `name_de` is not run through `ask_german`. Codex shows those
  names as German.
- **Openings are stamped checked.** `story._opening` sets `validated=True`
  on lines the workshop already stored. A day written into Chroma some other
  way would be spoken as checked.
- **The day check is "B1-legal", not i+1.** `allowed()` is the whole B1
  lexicon, not words met so far plus today's eight. `TOLERATED_NEW_WORDS` is
  per line. `story_day.md` asks for A2 while acts 1–2 allocate A1 targets.
  `MAX_LINE_WORDS` is 14 in code and 12 in the instruction.
- **A story test never fails.** `test_target_words_count_in_any_form` in
  `backend/tests/test_storyline.py` contains
  `assert not storyline.lemma_used("das Brot", "Zwei Brötchen, bitte.") or True`.
  Diminutive matching is untested.
- **Append-only is Python.** `store.collection()` returns the raw Chroma
  collection. Production code does not delete history. Two processes can
  collide on `count() + 1`; the second `append` errors. One writer is the
  assumption.
- **`store.py` and `agent_service.py` import each other.** The cycle works
  because both uses are at call time. `docs/CODE_STANDARDS.md` §9 says
  otherwise.
- **Earlier review, not re-tested after Chroma.** The list in
  `docs/STATUS.md` ("Earlier review, not re-checked after the rebuild")
  still stands: Teil 1/3 falling back to the Teil 2 generator, a
  Schreiben/Sprechen grade dropped whole when the rewrite fails the
  syllabus check, a failed correction shown as "Not yet checked" and not
  logged, Wortliste sentence extraction interleaving two columns, Sprechen
  scored from a browser transcript, inline prompts in `modules.py` /
  `teile.py` / `grammar.py`, `label_words` returning `{}` on failure.

## RACI

R = does the work. A = answerable for the outcome. C = consulted before the
change. I = informed. One A per row.

| Work | Mahi | Project manager | Developer | Product manager | AI / data | Tester |
|---|---|---|---|---|---|---|
| Story keep / revert, another `improve`, `context/story.md` | A/R | C | I | I | I | I |
| Mark cases `verified`, `prep-002` label, `evals baseline`, scorer sign-off | A/R | C | I | I | C | I |
| Start or schedule LoRA | A | I | I | I | I | I |
| Backend behaviour, API, store, story engine code | A | C | R | I | C | C |
| Web UX, copy, layout (`web/src`, excluding tests) | A | C | I | R | I | C |
| Eval harness, model quality measurements, story-data findings | A | C | I | I | R | C |
| Tests, regression, recording a fresh `npm run check` | I | C | C | C | C | R |
| `docs/PLAN.md`, `docs/STATUS.md`, this file | C | R | I | I | I | I |
| Invariants: append-only history, no model in scheduling or deterministic grading, lexicon on learner-facing German | A | C | R | I | I | C |

## Priorities

P0 is this tip. P1 is real and next. P2 waits.

### Developer — P0

1. `GET /api/story?day=N` must not append `day_opened` for a day the journey
   still treats as locked (`backend/web.py` `story_today`,
   `backend/story.py` `open_day`).
2. `/api/lesen/answer` and `/api/hoeren/answer` must grade against the
   server's reference (`backend/web.py`). The browser's `reference` field
   must not be what gets logged as `correct`.

P1: append-only enforced at the collection boundary; the
`store` / `agent_service` import cycle; inline exercise prompts moved toward
`agent/instructions/`; `label_words` returning `{}` with no error;
Schreiben/Sprechen holding back only the failed rewrite; a failed correction
still logged as an attempt; Teil 1 and 3 generators that keep their own Teil
label; the duplicated FSRS update in `project.py`.

P2: repeated literals, the `MAX_RUNG_TEXT` comment, unused exercise
embeddings, `JANA_DB` honoured from `.env`, the spaCy-versus-lexicon note
missing from `docs/DECISIONS.md`, the Stage-4 MCP server.

### Product manager — P0

1. Codex (`478f511`) shows the full cast and every day's place once the
   story is written. Journey still hides future missions. Agree with Mahi
   whether that roster is a review surface or a spoiler for the learner,
   then change the screen. The unlock rule lives in `backend/journey.py`
   `codex`. Coordinate with the developer before editing that function.
   Own `web/src/features/codex/Codex.tsx` and `web/src/lib/copy.ts`.
2. Keep the failure UI that just landed: `LoadFailed`, the episode draft,
   the flashcard grade error. A new screen that swallows `.catch(() => {})`
   reopens a closed bug.

P1: `.waiting` in `web/src/styles.css` uses der-blue, which `docs/BRAND.md`
reserves for grammatical gender. Tutor and story correction notes mix a
German fix with English and are not syllabus-checked. Synthesised Hören
Teil 3 sends its text to the browser because the browser speaks it.

P2: layout against the longest realistic German compound. No new product
surface until the Codex decision is recorded.

### AI / data scientist — P0

1. Write Mahi's verification packet for the ten correction cases. Include
   `prep-002` as it stands: both `zur Schule` and `zu der Schule` are in
   `expected_corrected`, the miss is the rule id (`PREP_CONTRACTION` versus
   `PREP_DAT_FIXED`), and the run file is dirty at `4f8bb39`. Leave
   `verified` false. Do not run `evals baseline`.
2. Leave LoRA stopped. Leave `context/story.md` and `storyline improve`
   alone.

P1: measure and write up, without changing the stored story: bible
`name_de` skipping the German check; the day gate being the whole B1
lexicon; the A2-versus-A1 instruction mismatch; `MAX_LINE_WORDS` 14 versus
12. Flag the empty `reference_answer` on banked exercises (the dataset
builder already skips those rows).

P2: the bake-off already accepts `deepseek` and `gemma`. There is no
adapter to put on the Gemma side.

### Tester — P0

1. Regression on tip `478f511`: Codex roster (written day unlocks cast;
   unwritten day stays `???`; sixty rows), `strict_names` on the live NPC,
   failed episode send keeps the draft, failed flashcard grade stays on the
   card, failed loads show a retry, a stub model call does not land in
   `model_calls`. The Codex commit was not opened in the browser in the
   review or in this handoff.
2. Replace the `or True` assertion in
   `backend/tests/test_storyline.py` (`test_target_words_count_in_any_form`)
   with an assertion that can fail. If `lemma_used` is wrong for
   `Brötchen` / `Brot`, file that for the developer. Do not weaken the
   assertion to stay green, and do not lower the 80% coverage gate.
3. Run `npm run check` on the tip and record the real counts in
   `docs/STATUS.md`. The 330 / 83.93% line is the last figure written down,
   and it predates `478f511`.

P1: the client-supplied `reference` on Lesen/Hören once the developer
changes it; Sprechen scored from a browser transcript; any test that
asserts a wall-clock p99 inside the unit suite.

P2: `.claude/hooks/selftest.sh`. `uv run python -m backend.project rebuild`
against live `data/chroma/` only with Mahi's machine and a note of the
counts. `data/` is not in git.

### Project manager

P0 for this pass is this file and the PLAN / STATUS sync. Next: keep the
four P0s from colliding, and record Mahi's answers on the three Mahi-only
items when he gives them. Do not start LoRA, a baseline promotion, or
`storyline improve` in order to "unblock" the board.

## Do not touch

While the four are in parallel:

| Zone | Who may edit | Everyone else |
|---|---|---|
| `backend/**` except `backend/tests/**` | Developer | Leave it. Product asks before any change to `journey.codex` |
| `web/src/**` except `*.test.*` | Product manager | Includes `Codex.tsx`, `copy.ts`, `styles.css`, `Episode.tsx`, `Flashcards.tsx`, `LoadFailed.tsx` |
| `backend/tests/**`, `agent/tests/**`, `evals/tests/**`, `web/src/**/*.test.*` | Tester | Developer names the behaviour; Tester writes the assertion |
| `evals/cases/**`, `evals/baselines/**`, `evals/scoring.py` | Mahi | AI / data may read and may add a doc. `verified` stays false |
| `evals/runs/**` | Nobody commits these | Gitignored |
| `context/story.md`, `backend/storyline.py` improve path, `agent/instructions/story_*.md` | Mahi, when he asks for a story change | AI / data may report findings in a doc |
| `context/grammar_rules.toml` | Mahi | The `OTHER` rule is his approval |
| `train/**` runtime (any training command, `nightly`, adapter files under `data/models/`) | Mahi | Reading the code is fine. Running it is not |
| `docs/PLAN.md`, `docs/STATUS.md`, `docs/HANDOFF.md` | Project manager | Correct a fact with him rather than forking the plan |
| `docs/DONE.md`, `docs/review/SHIP_REVIEW_2026-12-04.md` | Project manager for status notes | The review body stays the record of that read |
| `.env`, `data/**` | Nobody commits these | Never read `.env` into a log or a commit |
| `agents/`, `llm_engineering/`, `production/`, `undercover/` | Nobody | Course reference trees |

Also, for every role:

- History collections are append-only. No `UPDATE` or `DELETE` on `event`.
  Derived tables (`item_state`, `grammar_state`, `confusion_edge`) are
  written by `project.py`.
- No model call on the scheduling path or the deterministic grading path.
- No German reaches a learner without `lexicon.check`, except the structural
  fields named in `modules.STRUCTURAL_KEYS`.
- Do not weaken a test, an eval, `TOLERANCE` (0.05), or the 80% coverage
  gate to get a green run.
- Do not force-push. Do not push to `main` from a side branch.
- `.env` is never read or committed. `data/` is never committed.

## Commands the others will need

```bash
uv sync && npm install
ollama serve                          # embeddings: nomic-embed-text
npm run dev                           # http://127.0.0.1:8420
npm run check                         # ruff, pyright, pytest ≥80%, web
uv run -m evals check                 # prints verified counts; changes nothing
uv run python -m backend.storyline report
```

`npm run gemma:base` is optional. DeepSeek needs `DEEPSEEK_API_KEY` in
`.env`. A remote eval or a story `improve` spends money and is Mahi's call.

## What this pass did not run

Docs only. `npm run check`, `backend.project rebuild`, the hook self-test,
evals, and the browser were not run. The Codex behaviour above was read
from `backend/journey.py` `codex`, `backend/tests/test_journey.py`, and
`web/src/features/codex/Codex.tsx` at `478f511`.
