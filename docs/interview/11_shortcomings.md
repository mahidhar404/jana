# 11. Shortcomings, ranked

Every weakness found in the code, as of 4 December 2026. For each: where it is, why it
matters, the fix, and what to say if an interviewer finds it first. Ranked by harm to
the learner, then by harm to the engineering claims.

A general line for any of these: **"I know about it, here is why it happened, here is
the fix, and here is where it sits in the plan."** Interviewers are not looking for a
system without flaws; they are looking for someone who can see their own.

---

## Tier 1. Plausible lies and lost work (the learner is harmed today)

These are the most expensive bug class in this product: nothing errors, and the learner
is told or credited with something false.

### 1.1 Off-syllabus nouns pass the vocabulary check

- **Where:** `backend/lexicon.check`: an unknown capitalised word after the first is
  "most likely a name".
- **Why it matters:** German capitalises every noun. "Wir besprechen die Rechtsprechung
  und die Gewaltenteilung." passes with nothing unknown. The system's most important
  guarantee ("never show unvalidated German") has a hole exactly where German is
  densest. The bake-off's syllabus numbers are inflated by it.
- **Why it survived:** the guardrail's tests check that made-up words are rejected, and
  the made-up words are lowercase. There is no set of "things it must reject" that
  includes capitalised nouns.
- **Fix:** names from a list (the `ARC` cast plus a first-name list); every other unknown
  capitalised word counts. Accept the rise in false rejections (the safe direction).
- **Plan:** first box of Phase 6, flagged to move earlier.
- **Say:** "I found it by writing adversarial inputs for the validator while documenting
  it. The lesson is that a guardrail needs a must-reject set, not just a must-accept set."

### 1.2 The check passes non-words

- **Where:** `lexicon._inflected`. "gehte" and "gegesst" pass (stem plus ending, and the
  stem plus `en` is a known verb).
- **Why it matters:** the docstring says the morphology "can only let a real word
  through, never invent one". It lets through wrong forms of real words. Only the
  strength of the authoring model stands between the learner and a wrong form.
- **Fix:** a full-form list generated once from the Wortliste and checked, or a
  morphological analyser; measured (Phase 6, spaCy decision).
- **Say:** "It's a vocabulary filter, not a grammar or morphology check, and I'd rather
  document that precisely than overclaim."

### 1.3 The story composer deletes the learner's sentence on a failed send

- **Where:** `web/src/features/episode/Episode.tsx`, `send`: `setDraft("")` before
  `await api.speak(...)`.
- **Why it matters:** the typed sentence *is* the retrieval attempt. Lose it once and the
  learner stops writing long sentences.
- **Fix:** clear after success; `useAction` keeps input until the write succeeds.
- **Plan:** Phase 1, box 1.

### 1.4 A failed flashcard grade is dropped, and a failed load says "nothing due"

- **Where:** `Flashcards.tsx`: `await api.grade(...).catch(() => {})`, then the card
  advances; `api.flashcards(...).catch(() => setCards([]))`.
- **Why it matters:** a lost review breaks spacing silently; an empty state shown for a
  server failure is a confident wrong statement.
- **Plan:** Phase 1 (`useLoad`, `useAction`, `StateMessage`; fourteen silent catches
  replaced).

### 1.5 The learner's override of the grader is ignored by the learner model

- **Where:** `core.Engine.override` appends `grader_override`; `project.rebuild` replays
  only `item_introduced` and `attempt`. `Engine._tally` ignores it too.
- **Why it matters:** the learner says "I was right", the UI accepts it, and FSRS keeps
  the lapse: the word comes back too soon, and the session counts it as missed.
- **Fix:** project overrides (replace the referenced attempt's grade), with a rebuild
  test. Architecture review first: it is the first event that amends another.
- **Plan:** Phase 1.

### 1.6 The tutor credits wrong sentences as correct productions

- **Where:** `tutor._log_production` logs every detected target as `correct: True`,
  grade Good, without checking the sentence. Detection uses the permissive morphology, so
  "gehte" counts as producing "gehen".
- **Why it matters:** FSRS is told a word was produced correctly at rung 3 when it was
  not. The story does this right (it checks first); the tutor does not.
- **Plan:** Phase 1.

### 1.7 Two answer routes trust the client

- **Where:** `/api/lesen/answer` and `/api/hoeren/answer` take the `reference` from the
  client and log `correct` from it.
- **Why it matters:** for one learner, not a security risk; for a public product, any
  logged score is forgeable. It also breaks the "answers stay on the server" principle the
  typed drills follow.
- **Fix:** mark by exercise id on the server, as grammar drills already do.

### 1.8 Paths where model German reaches the learner unchecked

- The tutor's `correction` and the story's correction notes (German mixed with English).
- Ten grammar drills banked before their answers were checked.
- A Schreiben or Sprechen grade whose rewrite fails the check is dropped whole, scores
  included, after up to three remote calls (only the rewrite should be held back).
- A German line whose correction fails the check is shown as "Not yet checked" (right)
  but not logged as an attempt (the retrieval signal is lost).

---

## Tier 2. The engineering claims are not yet backed by measurement

### 2.1 No record of model calls

- **Where:** `agent/models.Generation` holds provider, latency and tokens, and is thrown
  away. The `lexicon` docstring claims "the pass rate is recorded per model ... a metric
  that runs continuously in production". Nothing records it.
- **Why it matters:** no p95 latency, no cost, no first-try pass rate, no way to see a
  provider outage turning every line into a local-model line. "Latency is a pedagogy
  bug" cannot be acted on without latency data.
- **Plan:** Phase 2 (`model_call`, `telemetry.py`, `/api/telemetry`).
- **Say:** "The docstring describes the system I meant to build. I'd rather point that out
  than have you find it."

### 2.2 The eval number does not mean what it seems

- Ten cases, all drafted by Claude, none verified: the gate gates nothing.
- 45 of 50 is 9 of 10 cases; the honest 95% interval is 60% to 98%.
- The gate's 5-point tolerance is inside the noise at 50 cases.
- The baseline measures `gemma4:12b-mlx`; the learner is served Claude first.
- The only failure is a labelling ambiguity (`prep-002`), not a model error.
- One task of eleven is evaluated; the taxonomy covers articles and prepositions only.
- **Plan:** Phase 3 (intervals over cases, trivial baselines, paired comparison, the
  served model, Mahi's 50 cases), Phases 6, 11, 12.
- **Say:** chapter 7, 7.5, word for word.

### 2.3 The fallback chain hides failures

- **Where:** `agent/models.Fallback` returns the first success or the last failure;
  earlier failures are discarded; each retry in `ask_german` may go to a different
  provider.
- **Missing:** a record of which provider answered, a circuit breaker (a down provider
  costs its full timeout on every call), a cost guard of any kind.
- **Plan:** Phase 2 records it; a breaker is a small, unplanned addition worth a box.

### 2.4 FSRS is used with defaults and without a check

- Default population weights; the refit described in the docstring is not built (and
  needs about a thousand reviews to be worth it).
- Same-day reviews are treated as full reviews (FSRS-5's short-term terms `w17`, `w18`
  are unused): a same-session miss after a hit drops stability from 3.17 to 0.85.
- Drill grades are binary (Good or Again); latency is recorded and ignored.
- No calibration check: nobody has tested whether a predicted 80% recall comes true 80%
  of the time, so the exam-day forecast on the progress screen is unvalidated.
- **Say:** "The forecast is honest in direction, not yet in magnitude. Calibration is the
  test that would make it trustworthy, and it needs a few weeks of reviews first."

### 2.5 Retrieval is unmeasured

- No retrieval eval (MRR, recall@k); `nomic-embed-text` is chosen by convenience; German
  queries against German content have never been scored.
- Clip matching uses embedding similarity at 0.95, which is semantic, not exact.
- **Plan:** Phase 9.

---

## Tier 3. Architecture debts

### 3.1 Facts kept outside the log

- `story_turn.learner_input`: what the learner typed lives only in a content table.
- `exercise.seen_count`, `last_seen_at`: learner state updated in place.
- `session.ended_at`: updated in place (duplicated by an event, so nothing is lost).
- **Why it matters:** "save everything" (D9) and "replay gives the same journey" are only
  true if every fact about the learner is an event.
- **Plan:** Phase 5 (story lines as events); the unused `exposure` kind is the natural
  home for "seen".

### 3.2 Whole-log replays and per-call rebuilds

- `project.rebuild` on every session start and finish: O(events).
- `Engine._tally` replays every attempt in the log on every question and submit.
- `lexicon.build` reads the whole syllabus on every checked line.
- `memory._matrix` reads every vector on every search.
- `get_db` runs `init_db` (the whole schema script) on every request.
- **Why it matters:** none is slow today (105 events, 7,914 vectors); all grow linearly
  and are on the learner's path.
- **Fix, in order:** measure (Phase 10); incremental projection with `since_id`; process
  caches invalidated on write; `init_db` once at startup.

### 3.3 Untyped boundaries

- Routes return `dict[str, Any]`; the web app's `types.ts` is hand-written; nothing
  checks they agree. Answers are stripped from drill responses by hand (`public()`), not
  by type.
- Exercise prompts are inline strings returning free-form `JsonObject`; German fields
  are found by a deny-list (`STRUCTURAL_KEYS`), so a German field under a listed name is
  silently unchecked.
- `CorrectionResult.rule_id` is a plain `str`; `has_error` and `errors` can disagree.
- Event payloads have no schema per kind.
- **Plan:** Phases 4 and 7.

### 3.4 Dead and duplicated structure

- `confusion_edge` is declared and cleared on every rebuild, never written.
- `exposure` is a declared event kind nothing appends.
- `project.py` repeats its FSRS update for items and for grammar.
- `MAX_RUNG_TEXT = 4` disagrees with its comment (rungs 1 to 3).
- Literals repeated: the placeholder-gloss marker `[` in five modules, `86400.0`, the
  Ollama URL in two places.
- `web.py` calls `agent_service.explain_sentence` directly though `explain.py` owns
  explanations.

### 3.5 Two schedulers for one word

- FSRS schedules drills by each word's stability; the story brings words back at fixed
  offsets (1, 3, 7, 16, 35 days) regardless of stability. They can disagree about the
  same word.
- **Fix:** let the story ask FSRS which story words are near their 90% point; or, in
  Phase 5, plan the story returns and record that they are deliberately separate.

### 3.6 Routing that contradicts its own principle

- The docstring says English can run locally; every task calls `authoring()`, so every
  English explanation is a remote, paid call when a key is set.

### 3.7 Hand-rolled schema migrations

- `db.LATE_COLUMNS` adds missing columns at startup. Fine for one database; no ordering,
  no down-migrations, no record of which ran.

### 3.8 Heuristics on the learner's path

- Language detection (German or English) is two regexes of marker words; a short German
  line without a marker may be "rendered" instead of corrected.
- `story._scene` wraps day 61 to day 1 silently.

---

## Tier 4. Checks, tests and docs

### 4.1 The web app has types and a build, nothing else

No ESLint, no unit tests, no e2e. The Python side has 265 tests at 84%; the side the
learner touches has none. Phase 4.

### 4.2 Test smells

Some tests call private helpers or insert into `item_state` directly (bypassing the
projection they should exercise); one asserts a wall-clock p99 inside the unit suite
(flaky by construction).

### 4.3 Docs that disagree with the code

- `docs/BRIEF.md` still says SM-2, mypy, Typer, a Makefile, Python 3.12, and "no speech";
  the code uses FSRS, pyright, argparse, npm scripts, 3.13, and browser speech. (D8.)
- `docs/SPEC.md` says the story goes "Hyderabad to Hamburg"; `ARC` goes Frankfurt to
  Berlin.
- The exam date: 7 January 2027 in code, "late December 2026" in the brief.

### 4.4 Product gaps on record

- Lesen and Hören Teil 1 and 3 fall back to the Teil 2 generator and keep the requested
  label.
- Sentence extraction from the Wortliste interleaves the PDF's two columns.
- Sprechen grades a browser transcript; its score is indicative.
- The sixty days are titles and settings, not a planned curriculum (Phase 5).

---

## Tier 5. Process, honestly

- **The order was inverted.** The brief says evals first; the learner features and the
  web UI were built first, when the exam was the entire spec, and the evals were
  retrofitted. The retrofit is where the eval-first lesson was learned.
- **Most code was written by an AI pair-programmer.** The defence is the review process,
  the hooks, and being able to explain every line. The risk is the class of bug this
  chapter is full of: plausible, documented in confident docstrings, and wrong at the
  edges. Writing this guide, which meant checking every docstring against its code,
  found seven new problems in one day (1.1, 1.2, 1.5, 1.6, the served-model mismatch, the
  interval, story lines outside the log).
- **Security is thin because the threat model is thin.** One local learner. The learner's
  sentence goes straight into the correction prompt as the user message; a red-team set
  is planned (Phase 3), and "the learner's text is data" framing assembled in code is
  Phase 7. A public deployment would need auth, rate limits, cost caps and an injection
  review first.

## The three to lead with

If asked "what's the weakest part of your system?", pick one of these, in this order:

1. **The validator's proper-noun hole** (1.1): shows you test your own guardrails
   adversarially and understand the plausible-lie bug class.
2. **The eval's real sample size** (2.2): shows statistical literacy about LLM evals.
3. **No telemetry, and a docstring that claims a monitor** (2.1): shows you check your
   own documentation against the code and know that instrumentation comes before
   optimisation.
