# 10. The plan, and why it is in that order

The checklist is `docs/PLAN.md`; the reasoning is `docs/PLAN_REBUILD.md` Part 4. This
chapter is how to explain the plan in an interview: the order is the argument.

## 10.1 The foundation, in eight rules

"A base you can build anything on" means these hold, and every future feature is judged
against them:

1. **The event log is the truth.** Everything the learner does is an append-only event;
   everything else is derived or content.
2. **Code decides; the model writes words.** Grades, numbers, schedules and what is shown
   are computed in code. A model's German passes `lexicon.check` before anyone sees it.
3. **Every model call is recorded and every model change is measured.**
4. **Contracts are typed and tested.** One Pydantic model per response; the OpenAPI
   document, the web client and the MCP tools come from the same list.
5. **Least privilege by construction.** Each surface (browser, CLI, MCP) is a closed list
   of functions; answers never leave the server before submission.
6. **No store, service or framework without a measured need.**
7. **Fail closed, and never lose the learner's work.**
8. **The same checks on every layer.** Python and the web app both have lint, types,
   unit tests at 80% and e2e, before every commit.

## 10.2 Mahi's decisions (4 December)

| # | Decision |
|---|---|
| D1 | Public product in intent, built for one learner. No accounts. The design must not block a second learner |
| D2 | A learner id on every event, defaulting to the one learner (default; Mahi may overrule) |
| D3 | No deployment. Local product building only |
| D4 | Start from the foundation and tick each box in order, evolving daily from the evals |
| D5 | Keep all four providers (default) |
| D6 | Held-out split, case fields, mistake weights, gate thresholds: drafted as proposals; Mahi decides |
| D7 | Open: exam date, the `OTHER` rule, `prep-002`'s label |
| D8 | Update the brief to match the recorded decisions (default) |
| D9 | The sixty days pre-planned and saved as one connected workflow; everything the learner does is saved |

## 10.3 The phases, with the reason for the position of each

| # | Phase | Why here |
|---|---|---|
| 1 | Stop losing the learner's work | Bugs that destroy the learner's input or a review today. Nothing built later is trustworthy on top of a UI that loses writes. Cheapest, highest-trust fix first |
| 2 | Record every model call | Every later phase (evals on the served model, latency, cost, model comparison) needs this data. Measure before optimising |
| 3 | The eval harness to course standard (brief Stage 1) | Makes the number mean something: intervals over cases, trivial baselines, the served model, a gate that fails closed. Then Mahi's 50 verified cases |
| 4 | Contracts and checks on every layer | Typed responses make "no answer in the browser" a type, not a habit; the web app gets lint, unit tests and e2e |
| 5 | The sixty days, planned and saved | The product's centre (the story) gets a real curriculum. Comes after 1 to 4 so it is built on recorded calls, trustworthy evals and typed contracts |
| 6 | The level check in the eval report (Stage 2) | Every eval output scored for vocabulary; **the proper-noun hole fixed first** (a candidate to move earlier) |
| 7 | Every prompt a file | The inline exercise prompts become files with schemas, which turns the structural-key deny-list into a per-field allow-list |
| 8 | CLI and MCP (Stage 4) | New surfaces only once the core is typed and least privilege can be enforced by construction |
| 9 | Retrieval, only as far as measurements go | Cache the matrix, a deterministic rule card, a retrieval eval; a new encoder only if the eval shows misses |
| 10 | Latency | From Phase 2's data: the slowest learner-facing path first; confirm cache hits; stream English, never unchecked German |
| 11 | The judge, calibrated (Stage 6) | Only for what code cannot check; calibrated against Mahi's 100 labels before it gates anything |
| 12 | Local against API (Stage 7) | A leaderboard per rule with intervals, reliability, latency and cost; a model change lands only through the gate |
| 13 | Agent-maintained codebase (Stage 8) | The tiny eval split in the pre-commit hook; canary tests for provider quirks |
| 14 | Deployment | Out of scope (D3) |

**The one-sentence version of the order:** stop the bleeding, then instrument, then make
the measurement trustworthy, then harden the contracts, then build the big feature, then
add surfaces, then optimise only what the instruments say is slow.

**Why not the obvious order (features first)?** Because every feature after Phase 3 is
judged by the evals, and every optimisation after Phase 2 is judged by telemetry. Building
the story curriculum before the evals and telemetry exist would mean shipping it unmeasured
and then retrofitting the measurement, which is how the project started and the lesson it
learned.

## 10.4 Phase 1 in detail (the first box to tick)

- The story composer keeps the typed line until the reply arrives; a failed send leaves it
  in the box with the failure shown (`Episode.tsx`).
- A failed flashcard grade stays on screen with a retry; no review is dropped
  (`Flashcards.tsx`).
- `useLoad`, `useAction` and `StateMessage`: loading, empty, failed with what to do next,
  retry.
- Replace the fourteen silent `.catch` handlers; no screen can load forever.
- Failure copy in `copy.ts` says what to do next.
- A learner's override reaches the learner model (`grader_override` is logged and never
  projected).
- The tutor credits a target word only when the sentence was right.
- A test for each bug that fails before its fix.

Retention mechanism: **retrieval** (a lost typed line is a lost retrieval attempt) and
**spacing** (a lost grade is a lost review). Day 60: a learner who has lost one long
sentence to a network blip stops typing long sentences.

## 10.5 Phase 2 in detail (telemetry)

- A `model_call` table, append-only by trigger, written only by `backend/telemetry.py`.
  Its own table, not an event kind: model calls are operational facts about the system,
  not facts about the learner, and replaying the learner model must not have to skip them.
  (An architecture review of that choice comes first.)
- One row per `Generation`, failures included: trace id per learner action, task,
  provider, model, instruction and taxonomy hashes, latency, tokens (input, cached,
  output), attempts, words rejected by the check, outcome.
- A dated price table; cost per row.
- Ollama's `num_ctx` set explicitly and recorded (the default context window may silently
  cut long tutor histories).
- `GET /api/telemetry`: p50 and p95 latency, cost and first-try pass rate per task and
  model.
- Eval runs never write to the learner's database.
- The learner id column on `event` (D2), with the rebuild test.

Rejected: hosted tracing (LangSmith, Langfuse, OpenAI traces). The learner's German stays
on the machine, and a SQLite table answers every question the plan asks.

**Done when** every model call in a test session leaves exactly one row, failures
included, and the rebuild test still passes.

## 10.6 Phase 5 in detail (the sixty days)

The design, to be reviewed by the architecture reviewer first:

- **One curriculum for all sixty days, made before day 1 and saved,** that every surface
  reads.
- **Per day:** the scene (from `ARC`), an English plot beat that carries the story and
  ends on a reason to open the next day, the new words, the words brought back, the
  grammar point, the exam Teil, and whether it is a checkpoint.
- **Allocation by code, not by a model:** the Wortliste by theme and level, grammar points
  in prerequisite order, every B1 headword placed once and brought back at expanding
  intervals.
- **Saved as a versioned content table (`plan_day`)** plus a reviewable file in
  `context/`, with its hash stamped on every day opened.
- **German is never pre-written into the plan.** The plan holds English beats and word
  ids; German is generated, checked and banked ahead (day N+1's opening is banked before
  day N ends, so a day opens with no wait).
- **Everything the learner does stays in the event log**, linked to its plan day,
  including the story lines (today in `story_turn` only).
- **Mahi reviews the sixty plot beats** (Claude drafts them, marked as drafts).

**Done when:** all sixty days are planned and saved; replaying the log gives the same
journey; a test proves every B1 item is introduced exactly once and brought back at least
twice; day N+1 is banked before day N ends.

One design question to be ready for: **is a fixed sixty-day plan compatible with FSRS?**
Yes, if the plan decides *introductions and story returns* and FSRS keeps deciding *drill
reviews*. The plan says "this word arrives on day 12 in the Bürgeramt and returns in the
story on days 15, 19 and 28"; FSRS says "and drill it whenever its retrievability falls to
90%". The two are complementary, as the story docstring already argues; the plan just
makes the story half deliberate instead of whatever happens to be due.

## 10.7 How the plan is worked

- Top to bottom, one box at a time. A box is ticked only when its check passes and the
  change is committed; the commit goes beside it.
- Each phase ends with `npm run check`, a review of the diff, and a line in the daily log.
- A change to an instruction, a schema or a model is not done until the evals have run.
- Boxes marked (Mahi) are Mahi's to write or decide.
- The plan evolves: a new finding becomes a new box in the right phase, with the date.
  Writing this guide added six such boxes on 4 December (the override, the tutor's
  credit, intervals over cases, the served model, story lines in the log, timing the
  replays) and two at the top of Phase 6 (the proper-noun hole and non-words).

## 10.8 What the plan deliberately leaves out

- Deployment (D3), accounts, payments, multi-user.
- A vector database (revisit triggers have not fired).
- An agent framework, multi-agent orchestration, agentic RAG.
- Fine-tuning.
- A learner-facing model toggle.
- Hosted tracing.
- Gamification of any kind.

Each has its reason in Part 4.6 of `docs/PLAN_REBUILD.md`, and each is a good answer to
"what would you not build, and why?"
