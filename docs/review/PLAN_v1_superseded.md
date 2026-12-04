# Plan

> **Superseded by `docs/PLAN.md`.** This is the v1 checklist, kept as the record
> of what it said. Tick boxes in `docs/PLAN.md`, not here.

The checklist for the build. The reasoning behind every item, its course source and what
it rejects are in `docs/PLAN_REBUILD.md`; the per-file review of the four course repos is in
`docs/review/`. `docs/PLAN_PRODUCTION_ARCHITECTURE.md` is superseded by both.

## How this file is worked

- Top to bottom, one box at a time. A box is ticked only when its check passes and the
  change is committed; the commit goes beside it.
- Every phase ends with `npm run check`, a review of the diff, and a line in the daily log.
- A change to an instruction, a schema or a model is not done until the evals have run on it.
- Items marked **(Mahi)** are Mahi's to write or decide. Claude drafts only when asked, and
  marks drafts as drafts.
- The plan evolves: a new finding becomes a new box in the right phase, with the date.

## Decisions (4 December 2026)

Public product in intent, one learner in practice, no accounts. Local only, no deployment.
Start from the foundation and tick in order. The 60 days are planned and saved before day 1.
Defaults Mahi may overrule: a learner id on every event; keep all four model providers;
update `docs/BRIEF.md` to match the recorded decisions. Full table: `docs/PLAN_REBUILD.md` 4.2.

## Done before this plan

- [x] Split into `backend/`, `agent/`, `context/` (45d9d59)
- [x] The eval harness for the correction task (71adb25)
- [x] First baseline: `gemma4:12b-mlx`, 45 of 50 at k=5 (9ec804a)
- [x] UnderCover's checks: ruff, pyright, pytest at 80%, lefthook (3d1ac28)
- [x] The docs set and the review fixes (de05646)
- [x] Review of the four course repos, file by file, and this plan (4 December)
- [x] The interview guide, `docs/interview/` (4 December)

---

## Phase 1. Stop losing the learner's work

- [ ] The story composer keeps the typed line until the reply arrives; a failed send leaves
      it in the box with the failure shown (`Episode.tsx`)
- [ ] A failed flashcard grade stays on screen with a retry; no review is dropped (`Flashcards.tsx`)
- [ ] `useLoad`, `useAction` and `StateMessage` in `web/src/lib` and `web/src/ui`: loading,
      empty, failed with what to do next, retry
- [ ] Replace the 14 silent `.catch` handlers; no screen can load forever
- [ ] Failure copy in `copy.ts` says what to do next
- [ ] A test for each bug that fails before its fix
- [ ] A learner's override reaches the learner model: `core.Engine.override` logs
      `grader_override`, but `project.rebuild` never replays it, so FSRS keeps the grader's
      verdict (found 4 December; architecture review first)
- [ ] The tutor credits a target word only when the sentence was right: `tutor._log_production`
      logs every target it finds as a correct rung-3 attempt, errors and wrong forms included;
      the story already checks first (found 4 December)

## Phase 2. Record every model call

- [ ] `model_call` table, append-only by trigger, written only by `backend/telemetry.py`
      (architecture review of the table-versus-event choice first)
- [ ] One row per `Generation`, failures included: trace id per learner action, task, provider,
      model, instruction and taxonomy hashes, latency, tokens (input, cached, output), attempts,
      words rejected by `lexicon.check`, outcome
- [ ] A dated price table in `agent/models.py`; cost per row
- [ ] Ollama `num_ctx` set explicitly and recorded
- [ ] `GET /api/telemetry`: p50 and p95 latency, cost and first-try pass rate per task and model
- [ ] Eval runs never write to the learner's database (test)
- [ ] Learner id column on `event`, defaulting to the one learner (D2), with the rebuild test

## Phase 3. The eval harness to course standard (Stage 1)

- [ ] 95% intervals on every measure in the report
- [ ] Intervals over cases, not attempts: the k runs of a case fail together, so 45 of 50 is
      really 9 of 10 cases (95% interval 60–98%) (found 4 December)
- [ ] The eval measures the model the learner is served: the app's authoring chain starts at
      Claude, the baseline measured `gemma4:12b-mlx` (found 4 December)
- [ ] Baseline rows: "flag nothing" and "echo the input"
- [ ] Each miss printed beside its expected rule, key points and full record
- [ ] The gate fails a run that did not finish every case
- [ ] The gate refuses a baseline whose instruction or taxonomy hash differs from the files
- [ ] Draft for Mahi: keep a change only if it beats measured noise and worsens nothing past a tolerance
- [ ] Draft case fields for Mahi: `split` (eval, held-out, tiny), `tempts`, `difficulty`
- [ ] `evals/candidates/`: drafts written by code on an `OTHER` rule, exhausted retries, or a
      learner override; never into `evals/cases/`
- [ ] `evals/redteam/`: learner sentences that try to instruct the tutor, scored apart
- [ ] Concurrency cap for API runs; a spend estimate that refuses a paid run over a cap
- [ ] Test: no instruction file contains the input of any eval case
- [ ] **(Mahi)** Mistake weights, kappa, the split
- [ ] **(Mahi)** 50 verified cases and a review of `evals/scoring.py`
- [ ] Rerun at k=5 and commit the baseline over verified cases
- [ ] **(Mahi)** Stage 1 explain-back in `docs/LEARNING.md`

## Phase 4. Contracts and checks on every layer

- [ ] Pydantic response models for every route; drill responses have no `answer` field by type
- [ ] `operation_id` and a one-line description on every route; contract test against the OpenAPI document
- [ ] Access inventory: every route listed once as open or learner-write; test that it covers all
- [ ] Python: autouse fixture that unsets every provider key; importing `backend.web` or `agent`
      opens no socket; crash between event append and projection recovers; session-wide leak
      test (no answer in any response before submission)
- [ ] `server` dependency group and an isolated import check in `npm run check`
- [ ] Web: ESLint (the course's config) and Prettier; check typed rules run on TypeScript 7
- [ ] Web: vitest and Testing Library at 80%, WebGL stage excluded
- [ ] Web: Playwright e2e on the built app, a seeded e2e database with a hand-written lexicon,
      a model stand-in at the OpenAI-compatible endpoint, every provider key blanked
      (**Mahi** runs the Chromium download)
- [ ] e2e specs: a story exchange; no answer in any browser-bound response; an unchecked line
      labelled and not spoken; a flashcard grade survives a reload; a failed call keeps the draft

## Phase 5. The 60 days, planned and saved

- [ ] Design note: the `plan_day` content table, the file in `context/`, how the plan is versioned
      and stamped on each day (architecture review first)
- [ ] Allocation by code: every B1 headword placed on one day by theme and level, brought back at
      expanding intervals; grammar points in prerequisite order; an exam Teil per day; checkpoints
      every fifth day
- [ ] **(Mahi)** Review the 60 plot beats (Claude drafts in English, marked as drafts)
- [ ] The story, drills, grammar queue and exam rack read today's plan; FSRS reviews still blend in
- [ ] Each day's opening scene generated, checked and banked before the day is opened
- [ ] Every event linked to its plan day
- [ ] Every learner line in the story is an event, so the story replays from the log; today it
      lives only in `story_turn` (found 4 December)
- [ ] Tests: every B1 item introduced once and brought back at least twice; replaying the log gives
      the same journey; day N+1 is banked before day N ends
- [ ] The day's activity cards keep their promise to practise *that day's* scene (found 4 December,
      Journey walkthrough). Today: the Listening card ("Hear the scene again") opens on a random
      real recording from the whole corpus, unrelated to the day, and its dictation result is
      not logged as an attempt; `bank.unseen` prefers the day's exercise but serves an unseen one
      from any other day before generating one for this day; `teile.stock` counts unseen per slot
      across all days, so it can stop filling a day that has none. Fix: real clips chosen by the
      day's words, the dictation logged, the bank keyed by day, and card copy that says what the
      card does. A test per card that the task it serves belongs to the day
- [ ] The cast and the places become entities with ids in the plan (name, role, first day, the
      days they return), not free-text strings in `ARC`. The Codex reads them, and the Phase 6
      names list for `lexicon.check` is the same list. Today the Codex dedupes by exact string, so
      one person under two descriptions is two entries ("Personalchefin Frau Richter" and "Frau
      Richter"; Tobias, the Maklerin, Frau Neumann), the same staircase is two places, and the
      People line shows the episode title where it says role (found 4 December, Codex walkthrough)

## Phase 6. The level check in the eval report (Stage 2)

- [ ] **First in this phase, and a candidate to move ahead of Phase 2 (Mahi's call).**
      `lexicon.check` treats any unknown capitalised word after the first as a name, and German
      capitalises every noun, so off-syllabus nouns pass: "Wir besprechen die Rechtsprechung und
      die Gewaltenteilung." passes with nothing unknown. Names come from a list (the cast of `ARC`
      plus a first-name list); every other unknown capitalised word counts. A test with that
      sentence fails before the fix (found 4 December)
- [ ] Record that the check passes non-words such as "gehte" and "gegesst": it checks
      vocabulary, not forms. Decide with Mahi whether the correction model or a form list covers it
- [ ] Share of on-list words and the off-list words for every model output in an eval run
- [ ] Unit tests: separable verbs, compounds, inflected forms
- [ ] Decision on spaCy, measured, in `docs/DECISIONS.md`
- [ ] **(Mahi)** Stage 2 explain-back

## Phase 7. Every prompt a file

- [ ] Inline prompts in `modules.py`, `teile.py`, `grammar.py` move to `agent/instructions/` with schemas
- [ ] Test: no prompt string left in `backend/`
- [ ] "The learner's text is data" assembled in code, not in an editable file
- [ ] **(Mahi)** Experiment: reasons before the verdict in `CorrectionResult`, measured at k=5

## Phase 8. CLI and MCP server (Stage 4)

- [ ] `backend/surfaces.py`: the closed lists of functions for the CLI and MCP
- [ ] CLI: `jana drill`, `jana check`, `jana progress`, `jana eval run`
- [ ] `backend/mcp_server.py` over stdio: `check_sentence`, `get_due_drills`, `submit_answer`,
      `get_progress`; resources `jana://progress`, `jana://due-today`
- [ ] Tests: tool list pinned; one-line descriptions; no learner id, changeable item id, grade or
      `is_correct` in any schema; attempts carry `"via": "mcp"`; nothing on stdout
- [ ] Claude Desktop quizzes Mahi through it
- [ ] **(Mahi)** Stage 4 explain-back

## Phase 9. Retrieval, only as far as the measurements go

- [ ] Cache the embedding matrix in process; time search before and after
- [ ] Rule card by `rule_id` for the tutor and explainer, with the learner's last errors on it
- [ ] `evals/retrieval.py`: MRR and recall@k by id, in English, German and mixed (**Mahi** writes the cases)
- [ ] Only if misses: re-index with `bge-m3` and keep the better encoder
- [ ] Only if it helps the correction eval: few-shot from verified past corrections, eval cases excluded

## Phase 10. Latency

- [ ] Rank learner-facing paths by p95 from `model_call`
- [ ] Time `Engine._tally` and `project.rebuild`: both replay the whole log, per question and
      per session (found 4 December)
- [ ] Confirm prompt-cache hits from cached-token counts
- [ ] Stream English explanation fields; German waits for the check
- [ ] A latency budget per path in `docs/STATUS.md`

## Phase 11. The judge, calibrated (Stage 6)

- [ ] Key points scored in code where possible
- [ ] Judge instruction and schema: one question code cannot answer, checks before the verdict
- [ ] **(Mahi)** 100 labelled explanations by CSV round-trip
- [ ] Agreement (kappa) and position, length and self-preference bias reported
- [ ] An undecided judge counts as unknown, never pass
- [ ] **(Mahi)** Stage 6 explain-back

## Phase 12. Local against API (Stage 7)

- [ ] Leaderboard per `rule_id`: quality with intervals, reliability, latency, cost, thermal notes
- [ ] Local candidates run one batch at a time; DeepSeek and Claude runs each with **Mahi's** yes
- [ ] A model change lands only through the gate
- [ ] The written comparison report; the Inspect port
- [ ] **(Mahi)** Stage 7 explain-back

## Phase 13. Agent-maintained codebase (Stage 8)

- [ ] The tiny eval split in the pre-commit hook
- [ ] Canary tests for each provider quirk Jana depends on
- [ ] Hooks guard `evals/candidates/` promotion as they guard cases and scoring
- [ ] **(Mahi)** Stage 8 explain-back

## Phase 14. Deployment

Out of scope (D3). Reopened only by Mahi.

---

## Daily log

One entry per working day: what was ticked, the eval and telemetry numbers that moved, and
what the next box is.

| Date | Ticked | Numbers | Next |
|---|---|---|---|
| 2026-12-04 | Plan approved; course review in `docs/review/`; interview guide in `docs/interview/` | Baseline 45/50 attempts = 9/10 cases (95% CI 60–98%), 265 tests, 84.4% coverage. Writing the guide found 8 new boxes: the proper-noun hole and non-words in `lexicon.check`, overrides not projected, the tutor's unchecked credit, intervals over cases, the served model, story lines outside the log, whole-log replays | Phase 1, first box |
