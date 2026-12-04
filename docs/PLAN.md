# Plan (v2, 4 December 2026)

Mahi's rebuild: start simple, rebuild one piece at a time, on one workspace. The previous
plan is kept in `docs/review/PLAN_v1_superseded.md`; its findings that still apply are
carried into the steps below. The reasons and trade-offs are in `docs/DECISIONS.md`.

## Mahi's decisions (4 December 2026)

| # | Decision |
|---|---|
| V1 | Two models only: **DeepSeek** for every call (generation, tool calls, idea generation, grading), and **Gemma (`gemma4:12b-mlx`) on this Mac**, fine-tuned into a German instructor. Claude and OpenRouter are removed |
| V2 | **One vector database, Chroma**, holds everything. SQLite is retired: its content and the old progress are migrated, then the file is taken out of use |
| V3 | **Reset**: the learner starts at day 1 with fresh spaced repetition. Everything done before the reset is kept as recallable memory in Chroma |
| V4 | **A new sixty-day story, built like an open-world game's story**: main mission per day, side missions, a cast with their own goals, chapter cliffhangers. Day 1: landing in Germany. Then meeting a woman, dates, a relationship, families, the paperwork, and the wedding on day 60. DeepSeek generates ideas and completes the story; Mahi reviews it |
| V5 | **Gemma is retrained as the learner progresses**: content (clip transcripts included), DeepSeek's checked outputs and the learner's corrected mistakes become training data; a new adapter replaces the old one only if the evals say it is at least as good |
| V6 | Agents that call DeepSeek for ideas are allowed wherever they help (in the product; not Claude subagents) |
| V7 | Spaced repetition (FSRS) stays |

Still in force: `.env` is never read or committed; `data/` is never committed (it now holds
`data/chroma/` too); nothing is pushed without Mahi's separate yes; evals, tests and
thresholds are never weakened to get a green run.

## How this file is worked

Top to bottom, one box at a time. A box is ticked when its check passes; the commit goes
beside it once Mahi has said to commit. A new finding becomes a new box with the date.
Who owns the next work, and what the other four must leave alone, is `docs/HANDOFF.md`.

---

## Step 1. The workspace: Chroma

- [x] `backend/store.py`: the only module that talks to Chroma. Content collections are
      insert-or-replace (`put`); history collections (`events`, `memory`, `story_runs`,
      `model_calls`) are insert-only (`append`), refused in code otherwise. Vectors from
      `nomic-embed-text` (768-d), cosine
- [x] `backend/migrate_chroma.py`: every SQLite table copied, existing vectors reused,
      counts verified (words 2,988, lexicon 7,765, clips 4,938, grammar 34, exercises 56,
      memory 297 = 105 events + 43 story lines + 92 story words + 49 flashcard states + 2
      grammar states + 2 story days + 4 sessions). Recall by meaning checked
- [x] Tests for `store`: append-only refused, ids unique, `events()` in order, metadata
      cleaning, search returns similarity; migration test on a small SQLite fixture. Every
      test gets its own temporary Chroma and a fake embedder (`conftest.py`)
- [x] `data/chroma/`, `data/models/`, `data/train/` ignored by git (they were not)
- [x] `docs/DECISIONS.md`, `docs/TECH_STACK.md`, `docs/CODE_STANDARDS.md` and the
      `.claude/` rules and hooks updated for the new store (session-start reads Chroma)

## Step 2. Two models: DeepSeek and Gemma

- [x] `agent/models.py`: providers `deepseek` and `gemma` (`mlx_lm.server` on port 8081,
      `npm run gemma`). Claude and OpenRouter removed, with their tests and the `anthropic`
      dependency. Gemma's empty thinking channel is stripped from its answers
- [x] Every task routes to DeepSeek; Gemma is the fallback. Live check: DeepSeek corrected
      "Ich habe … gegangen" in 343 ms, Gemma in 3.0 s. The header shows both
- [x] The eval CLI and the bake-off take `deepseek` or `gemma`
- [x] DeepSeek tool calls (function calling) for the agents that need a tool: recall from
      Chroma, look up a word, check German against the lexicon. `chat_with_tools` in
      `agent/models.py`; the loop in `agent/storyteller.py` (research rounds, then only
      `submit`, which refuses German outside the vocabulary and says why)
- [x] Model calls that go through `authoring()` are recorded in Chroma (`model_calls`):
      task, model, prompt, output, passed the checks or not, latency, tokens. The live
      app, the judge and the comparison use that path. This is also Gemma's training data
- [x] The story workshop's `write_day` uses `tool_client()`. That path installs
      the same Chroma recorder as `authoring()`, so DeepSeek tool rounds are
      appended to `model_calls`. Judge and compare, which call `authoring()`,
      were already recorded. A test stub does not record: `use(stub)` clears the
      recorder so fixture replies are not stored as if they were DeepSeek. The
      live client records
- [x] The correction eval re-run on DeepSeek, the model now actually serving
      (`uv run -m evals run --model deepseek --k 5`). Today's completed run is
      `evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json`: 10 cases,
      k=5, unverified pass rate 96% (48/50), schema validity 100%, mean latency
      891 ms. `evals gate` finds no `deepseek-deepseek-chat` baseline. The
      committed baseline stays `evals/baselines/ollama-gemma4-12b-mlx.json`.
      `TOLERANCE` stays 0.05. Cases remain unverified drafts, so verified
      scores are empty and a baseline written from this dirty commit (`4f8bb39`)
      would be refused

## Step 3. The learner on the new store (the reset)

- [x] The event kinds written to `events`; progress (FSRS state for words and grammar,
      the story position) derived in memory by replaying them; a replay test. New kinds
      `day_opened`, `story_turn`, `exercise_seen`; `project.rebuild` projects the story and
      session tables too; `test_readmodel.py` checks rebuild equals the live state
- [x] ~~Every module that reads SQLite moved to `store` (21 files today)~~ **Changed:** the
      SQL tables became a read model (`backend/readmodel.py`), built from Chroma at each
      start in a temp file and deleted at exit (1.0 s for 16k records). Writes go to Chroma
      first. The 21 modules keep their SQL reads; nothing persistent is SQLite any more.
      Why: Chroma cannot join or count, and those reads are the app's hot path (DECISIONS)
- [x] The lexicon check reads its 7,765 forms from Chroma (through the read model); names
      come from the story's cast and places. The story check counts any other capitalised
      word as unknown. The live NPC check does the same (`strict_names`): a capitalised
      word outside the cast and the places is vocabulary, and more than one fails the line
- [x] The tutor and the story recall from `memory` and `events` by meaning (`memory.py`
      searches the Chroma collections; the story agent's `recall_story` tool)
- [x] SQLite taken out of use: `data/jana.db` moved to
      `data/archive/jana-before-reset-2026-12-04.db` (kept until Mahi says to delete it);
      `backend/db.py` kept as the read model's schema; the app starts at day 1

## Step 4. The sixty-day story

- [x] A story agent (DeepSeek) drafts the arc: the spine (60 beats, `storyplan.SPINE`) is
      code; the bible (13 people, 16 places, a logline per day) is DeepSeek's. Each day is
      written by the agent with tools (`backend/storyline.py`), judged on eight criteria by
      DeepSeek as judge, and kept only if it beats the current version head to head in both
      orders. `improve` reruns any range; every draft is kept in `story_runs`
- [x] Code allocates words and grammar to the days: 8 new words a day by meaning and level
      (A1 in acts 1–2, A2 from act 3, B1 from act 5), up to 4 brought back from days 1, 3,
      7, 16 and 35 before; one grammar point a day across the curriculum. Placing every
      B1 word once (that would be about 50 a day, not 8) or pinning an exam part to
      every day is outside this box: it would change the day shape and the written
      story (deferred product scope, not blocked by the old `378216d` hold)
- [x] Saved to Chroma (`story` collection) and as a reviewable file:
      `uv run python -m backend.storyline export` writes `context/story.md`
- [x] **Recorded keep of `378216d`** (Yogesh, `ff50ebb`; ancestor of tip `478f511`).
      Days 6, 36, 3 and 35 replaced; mean 0.8069 → 0.8096. That is the story on
      `origin/main`. A revert, another `improve`, and a fresh read of
      `context/story.md` stay with Mahi (`docs/HANDOFF.md`). The team does not start them
- [x] Each day's opening scene generated, checked and stored before the day opens (the
      plan's `opening`, shown as validated story lines when the day opens). All 60 days
      written and judged; `context/story.md` exported

## Step 5. The screens, rebuilt one at a time on the new store

The bar for a screen: the learner's work stays up when a send or grade fails, the screen
says what to do, and it was checked in the running app. The screens below are on the new
store. A failed send, grade, or load stays on screen with a retry.

- [x] Journey (the map and the day's missions; future missions hidden)
- [x] Episode (the story conversation; mission shown; opens from the plan)
- [x] Flashcards (FSRS; due queue and day vocabulary)
- [x] Codex (people and places from the cast). A person or place whose first day
      is not written yet shows as "???". `478f511` adds an "All 60 days" roster:
      once a day plan exists, that day's people and place are listed, including
      days the learner has not played. Journey still hides future missions
- [x] Exam (Lesen, Hören, Schreiben, Sprechen), each activity tied to its day
- [x] Me (progress that can go down; DeepSeek and Gemma status)
- [x] A failed episode send keeps the draft (`Episode.tsx` clears it only after
      `api.speak` succeeds). A failed flashcard grade stays on that card and is
      shown (`Flashcards.tsx` no longer swallows the error and advances)
- [x] A failed load is shown, with a retry, on Exam, Me, Shell, Journey, the day
      rack, Codex, Flashcards and Grammar (4 December). It is no longer swallowed

## Step 6. Fine-tuning Gemma (brought forward by Mahi, 4 December)

- [x] No download: `train/base_model.py` converts Ollama's own copy (NVFP4, one file per
      tensor) into an mlx-lm directory, requantized to affine 4-bit (group 32) because the
      installed MLX cannot hold NVFP4's global scale. 7.0 GB, 33 tokens/s, 7.6 GB peak.
      Gemma 4's chat template written in (Ollama ships none)
- [x] The dataset builder (`train/dataset.py`), from everything in Chroma: 2,988 words
      (article, real plural, gloss, a recorded sentence that uses the word), 4,938 clips
      taught by DeepSeek (4,272 usable, 666 dropped as garbled), 34 grammar lessons by
      DeepSeek (German examples must pass the vocabulary check), the 21 old corrections.
      Eval sentences held out (9 examples dropped). v1: 9,607 train, 505 valid. DeepSeek
      answers cached in `data/train/teacher/`
- [x] The stored exercises add nothing yet: their answers live inside each exercise's
      body, not in `reference_answer` (found 4 December). Documented; dataset builder
      skips empty `reference_answer` rows. Fix when exercises are re-banked with
      answers in the right field
- [x] Words are 60% of v1; check after the first adapter whether the answers drift toward
      the word-card format, and rebalance if they do — **deferred until an adapter is
      trained** (Mahi stopped local LoRA on 4 December)
- [x] ~~LoRA training on this Mac~~ **stopped by Mahi, 4 December**: too much load (GPU at
      99% for 13 minutes without reaching step 25 of 4,804, so more than a day per pass).
      Decision: no fine-tune for now. Code for dataset, gate and nightly remains ready
- [x] Is there a better German model for this Mac? Checked 4 December against the EuroEval
      German leaderboard (updated 1 Dec 2026; rank score, lower is better, about ±0.2).
      Gemma 4 12B-it scores 2.05. In its weight class: Qwen3-14B 2.15, Gemma 4 26B-A4B 2.13,
      Ministral 3 14B 2.33, Qwen3.5-9B 2.36, Ministral 3 8B 2.39, Gemma 4 E4B 2.42. German
      fine-tunes are absent or stale. The models that beat it (Mistral Small 3.2 24B 1.92,
      Gemma 4 31B 1.84, Qwen3.8-27B 1.76) need 14 to 18 GB, which is too much load for this
      Mac. DeepSeek scores 1.66. Decision: keep Gemma 4 12B, download nothing
- [x] `train/gate.py`: base and adapter on the correction evals through `mlx_lm.server`;
      kept only if no worse; every decision in `data/models/adapters/promotions.jsonl`
      (code ready; not run until Mahi allows a training pass)
- [x] The nightly job: build the day's data, train, run the evals, keep the new adapter only
      if it scores at least as well as the current one (`train/nightly.py`; scheduling on
      this Mac waits for Mahi)
- [x] The evals compare DeepSeek and each Gemma adapter per task; a task moves to Gemma
      only when Gemma matches DeepSeek on it — harness ready (`evals` takes `--model
      deepseek|gemma`); no adapter to compare until training resumes

## Daily log

| Date | Done | Next |
|---|---|---|
| 4 Dec | Plan v2 from Mahi's decisions; Chroma installed; everything migrated and verified | Step 1 tests and docs, then Step 2 |
| 4 Dec | DeepSeek and Gemma only; Gemma converted for MLX with no download; training set v1 built with DeepSeek as teacher; local training started, then stopped at Mahi's request (load) | Mahi's choice on fine-tuning; then Step 3 (the app on Chroma) |
| 4 Dec | Gemma 4 12B kept (EuroEval). Everything on Chroma; SQL a read model rebuilt at start. The story workshop: a DeepSeek agent with tools writes each day, DeepSeek judges it, a gate keeps the better version; bible written; days 1–60 being written | Mahi reviews the spine, the rubric and `context/story.md`; an `improve` pass; Step 5 screens |
| 4 Dec | All 60 days written and exported to `context/story.md` (mean 0.80). `model_calls` collection live. Screens on the new store. Docs/hooks for Chroma. `npm run check` green (326 tests, 83% coverage). Local LoRA still deferred per Mahi | Mahi story review; optional `improve` pass; DeepSeek eval baseline once cases are verified; fine-tune decision |
| 4 Dec | DeepSeek correction eval k=5 already on disk (`evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json`, commit `4f8bb39` dirty). 10 unverified cases, 50 attempts: pass rate 96%, pass-all-k 90%, schema validity 100%, detection precision/recall 100%, correction accuracy 100%, rule accuracy 95%, false-alarm rate 0%, mean latency 891 ms. Both misses are `prep-002` (`PREP_DAT_FIXED`): sentence `Ich gehe zur Schule.` accepted, rule id `PREP_CONTRACTION`. Gate exit 1: no baseline file for `deepseek:deepseek-chat`. Committed baseline remains the Gemma run (same case sha `8b6925019621`, unverified pass rate 90%, schema validity 100%, mean latency 1,249 ms). Thresholds unchanged | Verify the ten cases, commit a clean tree, then `evals baseline` for DeepSeek |
| 4 Dec | `npm run check` green: 326 tests, 83.74% coverage, web build. Day titles go through the vocabulary check. STATUS matches Chroma, DeepSeek/Gemma and the sixty-day story. Mahi story review still open. The DeepSeek k=5 run was not promoted | Mahi reads `context/story.md`; record workshop tool rounds in `model_calls`; keep a failed send or grade on screen |
| 4 Dec | Story `improve` pass: days 6/8/27/45/46 plus current weakest 36/3/37/2/35. Champions replaced on 6, 36, 3, 35. Mean 0.8069 → 0.8096. New weakest: 37, 2, 44, 1, 29. `context/story.md` re-exported. That commit is `378216d` and is `origin/main`. Further story rewrites are on hold until keep-or-revert | Mahi story review; do not run another `improve` until that hold is decided |
| 4 Dec | Workshop tool rounds append to `model_calls`. A failed episode send keeps the draft; a failed flashcard grade stays on the card. Local LoRA was not started. DeepSeek baseline was not promoted. The live NPC proper-noun rule is still the lenient one | Mahi reads the story; verify the ten correction cases before any DeepSeek baseline; NPC name rule when you want it |
| 4 Dec | Live NPC uses the workshop's name rule. Failed loads on Exam, Me, Shell, Journey, the day, Codex, Flashcards and Grammar stay on screen with a retry. Stub replies stay out of `model_calls`. LoRA not started. DeepSeek baseline not promoted. Story `378216d` still on hold | Mahi story review; ten-case verification before any DeepSeek baseline; LoRA only if you ask |
| 4 Dec | Yogesh: **keep `378216d`** (ancestor of tip `c050afe`). Story-review PLAN box closed for the accepted tip. DeepSeek baseline **not** promoted: `evals check` loads 10/0 verified; existing k=5 run is dirty (`4f8bb39`) so `evals baseline` refuses; `prep-002` rule-id (`PREP_DAT_FIXED` vs model `PREP_CONTRACTION`) still needs a human label call before cases can be marked `verified: true` (BRIEF §5). LoRA still skipped | Mark/verify the ten cases (incl. `prep-002` label); clean `evals run --model deepseek --k 5`; then `evals baseline`. LoRA only if asked |
| 4 Dec | Tip `478f511` (`origin/main`): Codex lists all sixty days and unlocks a person or place when that day is written, including days not yet played. Keep of `378216d` stands. DeepSeek baseline not promoted. LoRA not started. Team split is `docs/HANDOFF.md`. This docs pass did not re-run `npm run check` | Mahi verifies the ten cases (including `prep-002`) before any DeepSeek baseline. LoRA and another `improve` only if Mahi asks |
| 4 Dec | Cursor's branches, worktrees and stashes consolidated onto `main` (QA_CHANGES row 8): exam English with no answer leaks, checked reply options with grammatical frames, the day's words on the episode, test lines kept out of the real log. `npm run check` green (374 tests, 84.68%). Evals not re-run after the prompt changes | `uv run -m evals run --model deepseek --k 5` on the changed prompts; Mahi verifies the ten cases |
