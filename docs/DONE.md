# What was built — 4 December 2026

A plain reading of the work on `main` after the Chroma rebuild and the sixty-day
story. For the checklist that drove it, see `docs/PLAN.md`. For why each choice
was made, see `docs/DECISIONS.md`.

## In one sentence

Jana now keeps everything in one Chroma workspace, talks to DeepSeek (with Gemma
as a local fallback), writes and judges a sixty-day romance-and-settling story
before the learner arrives, and serves that story through the existing Journey /
Episode / Codex / Exam / Me screens.

## Architecture that landed

| Piece | What it is |
|---|---|
| `backend/store.py` | The only module that writes Chroma. Content is replaceable; `events`, `memory`, `story_runs` and `model_calls` are append-only |
| `backend/readmodel.py` | At each process start, builds a temporary SQL copy from Chroma (~1 s) so the old join/count queries still work |
| `backend/migrate_chroma.py` | One-shot copy from the old SQLite into Chroma. The old file is in `data/archive/` |
| `agent/models.py` | DeepSeek and Gemma only. Claude and OpenRouter are gone |
| `agent/storyteller.py` | Agentic RAG: research tools, then submit, with a hard cut after research rounds |
| `backend/storyline.py` | Offline workshop: write → check → judge → head-to-head gate → keep or discard |
| `backend/storyplan.py` | Hand-written 60-beat spine; reads the bible and day plans from Chroma |
| `agent/trace.py` + `model_calls` | Live calls and the story workshop's tool rounds are recorded for cost and for future Gemma training |
| `train/` | Dataset builder, LoRA runner, eval gate, nightly job — code ready; local training stopped at your request |

## The sixty-day story

- Spine (acts, Goethe topics, beats) is code.
- Bible (cast, places, day outlines) is DeepSeek's, inside that spine.
- Each day: eight new words by meaning and level, review words at expanding
  intervals, one grammar focus, an opening scene that must pass the vocabulary
  check and use at least half its target words.
- A day is kept only if the computed checks pass and DeepSeek-as-judge either
  has no champion yet, or the challenger wins head-to-head in both orders (or
  splits and scores higher).
- Read it with `uv run python -m backend.storyline export` → `context/story.md`.
- Improve any range later with `uv run python -m backend.storyline improve --from N --to M`.
- Latest `improve` pass (4 Dec): mean 0.8096 (was 0.8069). Days 6, 36, 3, 35 replaced; weakest now 37, 2, 44, 1, 29.

## Screens on the new store

- **Journey** shows each day's mission once unlocked; future days stay blank.
- **Episode** opens from the stored plan; the mission sits above the composer.
  A failed send leaves the typed line in the box.
- **Flashcards** still schedule with FSRS; day vocabulary comes from the plan.
  A failed grade stays on that card and says so.
- **Codex** lists the bible's people and places, and (from `478f511`) every
  day's place and people under "All 60 days". A cast entry unlocks when its
  day has been written, including a day the learner has not played. Until then
  the name is `???`.
- **Exam** modules stay day-anchored.
- **Me** shows due / answered / tracked / exam-day forecast, and which of
  DeepSeek or Gemma is up.

## What you still do by hand

These are not incomplete code — they need your judgement:

1. **Story.** Kept `378216d` (Yogesh, `ff50ebb`). It is an ancestor of tip
   `478f511` on `origin/main`. The PLAN box records that keep. A revert, another
   `improve`, and a fresh read of `context/story.md` stay with you. The team
   does not start them (`docs/HANDOFF.md`).
2. **Fine-tuning.** Local LoRA was stopped because it pinned the GPU. When you
   want an adapter: cloud GPU, or leave Gemma untrained. The gate will only keep
   an adapter that matches the base on the correction evals. Still skipped.
3. **Eval cases / DeepSeek baseline.** Still blocked on human verification.
   Automation on 4 December: `uv run -m evals check` → 10 cases, 0 verified;
   existing DeepSeek k=5 run
   `evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json` is 96%
   unverified pass (48/50), schema 100%, mean latency 891 ms, but **dirty**
   (`4f8bb39`) so `evals baseline` refuses; both misses are `prep-002` (German
   `Ich gehe zur Schule.` accepted, rule tagged `PREP_CONTRACTION` vs case
   `PREP_DAT_FIXED`). BRIEF §5: unverified cases are not a regression gate.
   After cases are `verified: true` (and `prep-002` labelled), run
   `uv run -m evals run --model deepseek --k 5` on a clean tree, then
   `uv run -m evals baseline …`. Committed baseline remains
   `evals/baselines/ollama-gemma4-12b-mlx.json`.
4. **Open questions** in `docs/STATUS.md` (exam date, `OTHER` rule, `prep-002`
   label, scorer ownership).

## How to run it

```bash
uv sync && npm install
ollama serve                                          # embeddings: nomic-embed-text
npm run gemma:base                                    # optional local fallback
npm run dev                                           # http://127.0.0.1:8420
uv run python -m backend.storyline report             # story scores
uv run python -m backend.storyline export             # context/story.md
npm run check                                         # ruff, pyright, pytest ≥80%, web
```

`.env` needs `DEEPSEEK_API_KEY`. Data lives under `data/chroma/` and is never
committed.

## Checks at ship

Re-run on 4 December 2026 at `e6738fb` (title_de lexicon gate + ship review):

- `npm run check`: ruff format/check clean, pyright 0 errors, **326 passed**, coverage **83.74%** (≥80%).
- Web: `tsc --noEmit` and Vite build into `backend/static/app/`.
- Lefthook refuses a commit that skips the checks.

Re-run later the same day, after workshop `model_calls` recording and the
failed-send / failed-grade fixes (LoRA not started, DeepSeek baseline not
promoted, story `378216d` left as-is):

- `npm run check`: ruff and pyright clean, **328 passed**, coverage **83.93%**.
- Web: `tsc --noEmit`, **4 vitest** cases, Vite build into `backend/static/app/`.

Re-run after the NPC name rule and the load-failure screens (same exclusions:
no LoRA, no DeepSeek promotion, story `378216d` unchanged):

- `npm run check`: ruff and pyright clean, **330 passed**, coverage **83.93%**.
- Web: `tsc --noEmit`, **8 vitest** cases, Vite build into `backend/static/app/`.

## What deliberately was not done

- Restarting LoRA training on this Mac. Mahi stopped it; this pass did not start it.
- Promoting the DeepSeek correction run. The ten cases are still unverified and
  the measured run is dirty; see above.
- Placing all 2,988 B1 words into the sixty days, or an exam part on every day.
  The allocator is eight new words a day. Changing that rewrites the story
  (deferred product scope).
- Re-banking exercises so `reference_answer` is filled. The dataset builder
  already skips empty rows. That waits on new exercises, not on a missing check.
- Publishing adapters trained on purchased course audio.
- Rewriting every SQL-reading module into pure Python over events (the read
  model was the chosen answer — see DECISIONS).
- Building the Stage-4 MCP server from the original brief.

## Smoke test

Re-hit on 4 December 2026 against the running app at `http://127.0.0.1:8420`
(uvicorn pid 1194, started earlier the same day from the Desktop tree, no
reload). Chroma present under `data/chroma/`. After `npm run check` the Vite
bundle was rebuilt on this commit.

| Request | Result |
|---|---|
| `GET /api/health` | 200. DeepSeek up (`deepseek:deepseek-chat`); Gemma down |
| `GET /api/journey` | 200. 60 days, 6 acts, all `written`. Today is day 1 with a non-empty mission. 59 locked days have empty missions |
| `GET /api/journey/day/1` | 200. Mission present. Eight activities (episode through due) |
| `GET /api/journey/day/30` and `/60` | 200. Locked, empty mission |
| `GET /api/codex` | 200. 13 bible people (Frau Schulz …) and 16 places (Flughafen BER …). Unmet entries stay locked |
| `GET /api/story?day=1` | 200. Mission, title, NPC, and turns. No 500 |
| `GET /api/storyline` | 200. `days_written` 60, mean score 0.8069 |
| `GET /` | 200. Built index |

No journey / codex / story wiring bugs were found in that pass.

That smoke predates `378216d` (mean was still 0.8069) and `478f511` (Codex
then kept unmet cast locked, and had no day roster). It is a record of that
run, not a description of the tip.
