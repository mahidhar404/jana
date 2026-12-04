# 1. The product and the intent

## 1.1 What Jana is

Jana is a German instructor for one learner preparing for the Goethe-Zertifikat B1. The
learner is Mahi, an Indian software engineer moving to Germany, around A1 today. The exam
date recorded in the code is 7 January 2027 (`backend/db.py`, `EXAM_DATE`); the brief of
30 October says "late December 2026". Which one is right is an open question for Mahi
(`docs/STATUS.md`).

It runs locally: a FastAPI server on `127.0.0.1:8420` serving a built React app, a SQLite
database, Ollama for the local model and embeddings, and optional API keys for Claude,
DeepSeek and OpenRouter.

What the learner does, in the order of a day:

1. **The episode.** One scene of a sixty-day story. The learner's character arrives at
   Frankfurt airport on day 1 and sits the exam on day 60. Each day is one place and one
   person (the border officer, the landlord, the colleague Anna). The learner types; if
   they type English, the character says it in German; if they type German, it is
   corrected with the grammar rule named. The language the learner types is the
   difficulty setting.
2. **The activity rack.** Vocabulary flashcards (FSRS-scheduled), typed drills, grammar
   drills in four shapes, and one or more exam Teile, all set in today's scene where the
   generator can manage it.
3. **Checkpoints.** Every fifth day is an exam-format checkpoint under real timing.
4. **Progress.** A recall forecast for exam day: the probability, per item, that the
   learner can retrieve it on that morning, computed from the FSRS state.

## 1.2 Who it is for, and the scope decision

The brief says "one learner", and its non-goals rule out accounts and multi-user. The
intent file was changed on 2 September to "a public product". On 4 December Mahi decided
(D1 in `docs/PLAN_REBUILD.md` 4.2): **public in intent, one learner in practice, no
accounts, local only.** The default taken with it (D2): a learner id column on every
event, defaulting to the one learner, so a second learner later is a data change and not
a schema migration.

How to say this in an interview: "It is single-tenant by decision, not by accident. I
added the learner id to the event schema because adding a column to an append-only log
later is the one migration I can't do cleanly, and it costs nothing now. Everything
else that multi-tenancy needs (auth, isolation, per-tenant cost limits) I deliberately
did not build."

## 1.3 The intent, and why it is a file

`intent/intent.md` is the north star:

> Make learning German feel good enough to do daily, and make what is learned stick
> for years rather than for the session.

It names the tension between the two goals and resolves it: **retention wins, but
deliberately.** It then makes "retention" concrete with four mechanisms, and every
feature is supposed to say which one it strengthens:

| Mechanism | What it is | Where it lives in the code |
|---|---|---|
| Spacing | Review just before forgetting, at expanding intervals | `backend/fsrs.py`, `backend/scheduler.py`, `story.REVIEW_OFFSETS` |
| Retrieval | Producing the answer, not recognising it | rungs 2 to 4, grammar `transform` and `order` |
| Encoding context | A memory with a story attached has more routes back | `backend/story.py`, `generation.scene_hint` |
| Desirable difficulty | Effort at recall builds stability | i+1 (`lexicon.TOLERATED_NEW_WORDS = 1`), no answer-peeking |

And "fun" is defined as four non-extrinsic things: narrative pull, visible competence,
honest progress (a number that can go down), and absence of friction. Streaks, points,
leaderboards, lives and loss-aversion mechanics are ruled out by name.

The test it gives for any feature: "Which retention mechanism does this strengthen?" and
"Is it still fun on day 60?"

**Why this matters in an interview.** It is the answer to "how do you make product
decisions when two options are both reasonable?" The intent file is a decision function,
written down, versioned with a change log, and loaded into every Claude Code session by
`CLAUDE.md`. When the scope changed (personal exam tool to public product), the file was
changed and the change was logged, rather than the code drifting silently.

Concrete decisions the intent forced, each traceable to code:

- **"Latency is a pedagogy bug."** An 11-second wait breaks the retrieval attempt it
  interrupts. This is why the exercise bank exists (`backend/bank.py`: 8 ms from the bank
  against 11.7 s generated) and why the story exchange is two calls, not one
  (`story.speak` then `story.reply`).
- **"Never show unvalidated German."** Every generated German string passes
  `lexicon.check` (chapter 4).
- **"One unknown word, surfaced."** i+1: one out-of-syllabus word is allowed and shown as
  new; two or more and the passage is regenerated.
- **"The app decides what to study."** The scheduler picks the queue; there is no
  curriculum menu.
- **"No dishonest metrics."** The recall forecast falls if the learner skips days.

## 1.4 What the model may and may not do

From `docs/SPEC.md`, and this is the single most important design principle to be able
to state crisply:

> Code does everything code can: scheduling, grading against a key, the syllabus check,
> the recall forecast. A model does what needs language: writing dialogue and exercises,
> finding and explaining errors in free text, grading Schreiben and Sprechen.

Four rules follow:

1. Every model output has a schema, and a reply that fails it is a recorded failure.
2. No German reaches the learner without passing the syllabus check.
3. A failure is shown as a failure: a correction that could not be checked never says the
   sentence was right; a grade that could not be produced is never a score.
4. The answer to a typed question never reaches the browser.

The brief's table for this is worth memorising, because it is the answer to "where do you
use the LLM and where don't you?":

| Task | Done by | Why |
|---|---|---|
| Scheduling reviews | Code (FSRS) | Maths, not language. Must be exact and testable |
| Checking an answer with a key | Code | String comparison after normalisation |
| Checking vocabulary level | Code | Deterministic, cheap, testable |
| Finding and explaining errors in free text | Model | Needs language understanding |
| Generating drill items | Model, then validated by code | Model creates; code checks format and vocabulary |
| Conversation practice | Model, constrained by the level check | Needs fluency; level is enforced by code |

(The brief still says SM-2 in that table; the code uses FSRS, and the decision is recorded
in `docs/DECISIONS.md`. Updating the brief is box D8 in the plan.)

## 1.5 The two goals: product and portfolio

The brief is explicit that Jana is also a portfolio project for AI engineering roles in
Germany, and that **the differentiator is the evaluation suite, not the app**: "Very few
[language apps] can show, with numbers, how often their AI tutor is right, when it is
wrong, and how a change made it better or worse."

Its engineering goals:

1. Eval-first: cases exist before the prompt meant to pass them.
2. Measured reliability: every case runs k times; variance is reported.
3. Local versus API with real numbers: quality, latency, cost, thermal load.
4. Agent-operable: a CLI and an MCP server.
5. Agent-maintained: hooks and skills that stop changes from silently breaking the evals.

Where each stands today (be honest about this):

| Goal | State on 4 December |
|---|---|
| Eval-first | Harness built for the correction task; 10 drafted cases, 0 verified. Stage 1 waits on Mahi's 50 cases |
| Measured reliability | k=5 runs, pass^k reported; no confidence intervals yet; noise not measured |
| Local vs API | Bake-off script exists (`evals/bakeoff.py`); only the local baseline is committed |
| Agent-operable | Not built. A terminal session runner exists (`backend/session.py`); no CLI package, no MCP server |
| Agent-maintained | Partly: Claude Code hooks guard invariants and refuse `--no-verify`; no eval runs in the hook |

## 1.6 The build stages in the brief

The brief orders the work into stages, each closed by Mahi's own explain-back in
`docs/LEARNING.md` (the learning is part of the deliverable):

0. Repo foundation
1. Eval harness and first prompt
2. Level checker
3. Learner features
4. CLI and MCP server
5. Web UI
6. LLM judge and judge validation
7. Local vs API report and the Inspect port
8. Agent-maintained codebase

The code was not built in that order. The learner features and the web UI (stages 3 and
5) were built first, in an earlier phase of the project when the exam was the whole
spec; the eval-first pivot came after. That history is visible and worth owning in an
interview: "I built the product first and then retrofitted the evals, and the retrofit
is where I learned why eval-first is the right order: the first eval run surfaced a
labelling ambiguity (prep-002) that no amount of product work would have found."

## 1.7 Where the product is genuinely good

Things to point at with confidence:

- **The event log and the projection.** Correct, tested, and it paid off once already.
- **The vocabulary check as a chokepoint.** One function, one route for all generated
  German, retry with feedback, and a recorded failure when it gives up.
- **The split between the learner's line and the reply** in the story: a latency
  decision made for a pedagogical reason.
- **Real audio for Hören.** 4,938 clips of real recorded German, cut and aligned with
  whisper.cpp, used when a recording of the exact sentence exists (cosine at least 0.95)
  and synthesis only as fallback.
- **No answer reaches the browser for typed questions.** Questions carry an id; the
  answer stays on the server and is marked by id.

## 1.8 Where it is weak (the summary; chapter 11 has the detail)

- The evals cover one task (correction) of the eleven the agent layer performs.
- There is no record of model calls: no latency percentiles, no cost, no failure rate.
- The web app loses the learner's typed line when a story send fails, and swallows
  fourteen errors silently.
- The sixty days are titles and settings, not a planned curriculum.
- A learner's override of the grader is logged and then ignored by the learner model.

## 1.9 Practise saying

- "Code decides, the model writes words."
- "The log is the product; everything else is a projection."
- "A beginner can't audit the German, so the code does."
- "The intent file is a decision function, and it has a change log."
- "The eval set is ten cases I haven't verified yet; here's the plan to make the number
  mean something."
