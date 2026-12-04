# Ship review — Chroma rebuild and story system

4 December 2026. Read of the code on `main` (then a one-line invariant fix on
this branch). Architecture against `jana-architecture` and `docs/CODE_STANDARDS.md`;
pedagogy against `german-pedagogy`. Read-only except one critical save-path gap.

**Verdict: pass with findings.** The four load-bearing invariants hold after the
title check below. No remaining critical break. Several PLAN boxes are ahead of
the code, and the story's German is syllabus-legal rather than i+1.

## Verdict by check

| Check | Result |
|---|---|
| 1. `store.py` HISTORY includes `model_calls`; `put` / `remove` / `update_metadata` refuse | Pass |
| 2. `agent/` never imports `backend/`; only `agent_service.py` imports `agent` | Pass |
| 3. Story path: workshop → storyteller `submit` → `lexicon` check → save | Pass (title was the hole; now gated) |
| 4. Journey does not write learner progress | Pass (it is a view) |
| 5. PLAN vs reality | Several boxes ticked that the code does not yet earn |

## Critical issues

None remaining. One was found and fixed on this branch.

### Fixed: `title_de` skipped the syllabus check

`check_day` validated opening lines and nothing else. Journey and the episode
header show `title_de` as tappable German (`ActivityRack`, `GermanText`). That is
generated German reaching the learner without `lexicon.check`.

`backend/storyline.py` now runs the same `outside()` check on `title_de` before
`submit` accepts and before `_save_day`. Already-stored days were not re-gated;
spot-check of `context/story.md` titles looks B1-legal. An `improve` pass is what
would refuse a hard title that slipped through.

## 1. Store and append-only

`HISTORY = ("events", "memory", "story_runs", "model_calls")`. `put`, `remove` and
`update_metadata` raise `AppendOnlyError` on those four. `append` refuses content
collections. Tests covered `put` on `memory` and `model_calls`; this branch also
asserts `remove` and `update_metadata` refuse `model_calls`.

The SQL `event` table still has UPDATE/DELETE triggers. Writes go to Chroma first,
then the read model (`events.append`). `project.rebuild` still reproduces
`item_state`, `grammar_state`, story tables and session from the log
(`test_readmodel.py`).

Weaker than SQLite-as-truth:

- Append-only is Python, not the database. `store.collection()` returns the raw
  Chroma collection; a caller can `delete` / `update` history. Nothing in
  production does. `readmodel.publish` updates **content** metadata only.
- `.claude/hooks/guard-bash.sh` still greps for SQL `UPDATE/DELETE … event`, not
  Chroma.
- Sequence numbers are `count() + 1` under a process lock. Two processes can
  collide; the second `append` then errors. Documented as one writer.

`store.py` imports `embed` from `agent_service`, which imports `store`. That
circular import contradicts CODE_STANDARDS §9. It works because both uses are at
call time.

## 2. Agent boundary

`agent/tests/test_boundaries.py` holds:

- `agent/` imports neither `backend` nor `evals` (AST of non-test modules).
- Only `backend/agent_service.py` imports `agent`.
- Provider SDKs stay in `models.py` and `embeddings.py`.

`agent/storyteller.py` takes tools as plain functions. `agent/trace.py` records
through a callback the backend installs. Both keep the boundary.

## 3. Story path and German

Intended pipeline is the right shape:

1. Code allocates eight new words (level-gated by act) plus review words at
   expanding offsets (`REVIEW_OFFSETS`).
2. DeepSeek researches with tools, then `submit`.
3. `submit` runs `check_day`: vocabulary (`outside()`, which treats unknown
   capitalised words as failures, unlike live `lexicon.check`), cast, shape,
   ≥50% target-word coverage.
4. A day that fails those is not stored, whatever the judge says.
5. Head-to-head in both orders, then `store.put("story", …)` for the champion
   and `store.append("story_runs", …)` for every draft.

`agent/storyteller.py` does not import the lexicon; the backend passes `validate`.
`test_storyline.py` proves a hard opening is refused with the word named, and
that a first draft is kept only after that gate.

Gaps that are not the title hole:

- **Bible German is unchecked.** `story_bible` uses `ask`, not `ask_german`.
  Place `name_de` is shown as German in Codex and as the day's setting.
- **Live NPC is the lenient check.** `lexicon.check` still lets a capitalised
  mid-sentence word through as a name. PLAN Step 3 records this as open. The
  workshop closed it with `outside()`; `npc_line` did not.
- **`_opening` stamps `validated=True` without re-checking.** It trusts the
  workshop. A day written into Chroma some other way would be spoken as checked.
- **`DayPlan.main_mission_en`** is described as "in German" and named as English.
  Saved missions in `context/story.md` are English. CODE_STANDARDS §6: the
  instruction must not contradict the check.

## 4. Journey

`journey.py` writes nothing. `test_journey_writes_nothing` holds. Progress is
`story_day` / `story_turn` projected from `day_opened` and `story_turn` events.
Today is the first incomplete day; locked days have no activities and no mission.
Codex hides later people's descriptions.

The UI cannot open a locked day (`JourneyMap` disables the node). `GET /api/story?day=N`
can: `open_day` appends `day_opened` for any `N`. Defence is the client. A locked
day opened that way still shows as locked on the map until earlier days complete,
but the event is in the log.

## 5. PLAN vs reality — falsely ticked

Boxes whose text is not true of the code. Unticked "Mahi reviews the story" is
honest and is not listed.

### Step 2 — every model call in `model_calls`

`authoring()` installs the Chroma recorder. `write_day` uses `tool_client()`,
which returns a raw DeepSeek client and does **not** install it. `python -m
backend.storyline build` with a bible already present never calls `authoring()`,
so `trace.record` is a no-op for the expensive path. Live app tasks that go
through `authoring()` are recorded.

### Step 5 — screens keep the learner's work

The Step 5 preamble says a failed send or grade stays on screen with a retry.
PLAN_REBUILD §2.4 named these; they are still there:

- `Episode.tsx` still clears the draft **before** `api.speak` returns. A failed
  call drops the retrieval attempt. Catch sets `failed` and does not restore
  `draft`.
- `Flashcards.tsx` still `api.grade(...).catch(() => {})` and advances the card.
  An FSRS review can be lost while the deck moves on.
- Silent `.catch(() => {})` remains in `Me.tsx`, `Shell.tsx`, `exam/shared.tsx`.

### Step 3 — mixed tick

The lexicon-from-Chroma box is ticked and still says the live NPC proper-noun
rule is **open**. The first sentences are done; the last is not. A ticked box
that contains an open defect reads as done.

### Step 1 — stale, not false

The box still says history is `events` and `memory`. The code also has
`story_runs` and `model_calls`. The work is there; the text was not updated.

### Step 4 — 60 days

`context/story.md` has days 1–60, each with a score and version. That tick is
earned. "Every B1 word placed once" and "exam parts per day" are correctly still
open. The Mahi-review box is correctly still open.

### Step 6

Fine-tune **code** exists and local training was stopped. The nightly-job tick is
honest if read as "harness ready". There is no adapter and no nightly run.

## Pedagogy

Retention mechanisms the story should serve: encoding context (word in a scene),
spacing (planned returns), i+1, no unvalidated German.

**What it does.** Words are allocated by meaning and act-level. Returns at 1, 3,
7, 16, 35 days. FSRS still schedules drills. Opening must use at least half of
today's targets (added after a day that taught none). Formal *Sie* on day 1 fits
the border-control scene. Cast names are allowed explicitly.

**What it does not.** `allowed()` is the **whole B1 lexicon**, not words met so
far plus today's eight. The check is "is this B1-legal?", not i+1. A day-1
opening may use any B1 word. `TOLERATED_NEW_WORDS` is per line, so a six-line
opening may introduce six extra unknowns. Instruction `story_day.md` asks for
A2; acts 1–2 allocate A1 targets. `MAX_LINE_WORDS` is 14 in code and 12 in the
instruction.

Day 1's opening (`Sie fliegen heute an… Wo übernachten Sie?`) is grammatical B1
and not "a few words of German". The judge scores `level` and `learning`; it
cannot see the learner's actual known set, because the workshop does not pass
one.

`test_target_words_count_in_any_form` contains `assert not … or True`, which
never fails. Diminutive matching (`Brötchen` vs `Brot`) is untested.

Encoding-specificity for exam cards is still a claim: Listening was already
noted (QA_CHANGES #2) as a random clip, not the day's scene. Not re-verified
end-to-end in this pass.

## What was run

```
uv run pytest agent/tests/test_boundaries.py backend/tests/test_store.py \
  backend/tests/test_storyline.py backend/tests/test_journey.py \
  backend/tests/test_typed_answers.py backend/tests/test_web.py \
  backend/tests/test_readmodel.py -q
```

57 passed. Browser not used: no UI change except the review doc. `project rebuild`
not run against live `data/chroma/`.

## What was not run

Full `npm run check`, evals, live DeepSeek story `improve`, the running app.
Hooks `selftest.sh` not run.

## Follow-up the same day

The findings above stay as they were when this review was written. Later the
same day, still without a LoRA run and without promoting the DeepSeek baseline:

- `tool_client()` installs the `model_calls` recorder on the live workshop path.
- A failed episode send keeps the draft. A failed flashcard grade stays on the
  card and is shown. Exam, Me and Shell load errors are still swallowed.
- The live NPC proper-noun rule is unchanged.
- `378216d` is on `origin/main`. Further story rewrites stay on hold for
  keep-or-revert.
- `npm run check`: 328 passed, coverage 83.93%, plus 4 web vitest cases.

A later pass the same day closed the two code items still open above. The live
NPC check uses `strict_names`, so a capitalised word outside the cast and the
places counts as vocabulary. Exam, Me, Shell, and the other screens that
swallowed a failed fetch now show that failure and a retry. Stub replies stay
out of `model_calls` on purpose: they are not DeepSeek output.

## As of tip `478f511`

The sections above are the review as it was written, plus the same-day
follow-ups. Read `docs/HANDOFF.md` for who does what now.

- `ff50ebb` records the keep of `378216d`. The "hold for keep-or-revert" line
  in the follow-up is closed on the tip. Another `improve` still waits for Mahi.
- `478f511` shows all sixty days on Codex. People and places unlock when the
  day is written, including days the learner has not played. Journey still
  hides future missions.
- LoRA was not started. The DeepSeek baseline was not promoted.
- The falsely ticked items in section 5 (workshop `model_calls`, failed
  send and grade, swallowed loads, lenient live NPC names) were closed by
  `c3c921e` and `c050afe`. Risks that remain are in the handoff.
