# 3. The learner model: event log, projection, FSRS, scheduler, engine, grader

This is the deterministic heart of Jana and the part most worth knowing line by line.
None of it calls a model.

## 3.1 The event log (`backend/events.py`)

### What it is

One table, `event(id, ts, kind, payload_json)`, append-only by trigger. Every fact about
the learner is a row: a session started, an item was introduced, an attempt was made, the
learner disagreed with the grader.

```python
KINDS = {
    "session_started",  # {session_id, date}
    "session_ended",  # {session_id, n_attempts}
    "item_introduced",  # {item_id, modality, rung}
    "exposure",  # {item_id, modality, rung, exercise_id}
    "attempt",  # {item_id, modality, rung, exercise_id, response,
    #  correct, grade, latency_ms}
    "grader_override",  # {attempt_event_id, item_id, machine_correct,
    #  learner_correct, response, reference}
}
```

`append(conn, kind, payload, ts=None)` refuses an unknown kind, writes the payload as JSON
with sorted keys, commits, and returns the id. `replay(conn, kinds, since_id)` yields
`(id, ts, kind, payload)` in id order.

### Why an event log

The docstring says it plainly: "The scheduler will be wrong at first; when it improves the
log is replayed and the learner model is re-derived from day one." That only works if the
log records everything a future scheduler might need. So `attempt` carried an
FSRS-shaped grade (1 to 4) and a latency from the very first session, even though the
first projector, a Leitner ladder, ignored both.

**The payoff, collected:** FSRS replaced the Leitner ladder without migrating a single row.
That is the best story in the codebase. Tell it in an interview as "the decision that
already paid for itself".

**The rules for changing it** (`.claude/rules/python-core.md`):

1. A new kind goes into `KINDS`, gets a clause in `project.py` if it changes learner
   state, and gets a test that appends one, drops the derived tables, rebuilds, and checks
   the state. "A new event kind without a projector test is incomplete work."
2. Never rename or repurpose a kind. Old rows keep their meaning forever; the log is the
   one thing that cannot be migrated.

### Event sourcing vocabulary, for the interview

- **Event:** an immutable fact in the past tense.
- **Projection (read model):** state computed by folding over events. Here `item_state`,
  `grammar_state`.
- **Replay:** recomputing a projection from the start of the log.
- **Snapshot:** a saved projection at event N, so replay starts from N. Jana has none; it
  replays from zero every time (see 3.2, cost).
- **Upcasting:** translating old event shapes to new ones on read. Jana avoids needing it
  by never changing a kind's meaning and by tolerating missing fields
  (`p.get("grade") or ...`).

### What is weak about it

- **`grader_override` is logged but never projected.** `core.Engine.override` appends it;
  `project.rebuild` replays only `item_introduced` and `attempt`. So when the learner says
  "I was right", FSRS still counts the grader's AGAIN. The docstring on `override` says
  "This log is the eval set", and that is true (it is a stream of labelled grader
  disagreements), but the learner model ignores it. A plan box now covers it (Phase 1).
- **`exposure` is declared and never appended.** Nothing writes it, nothing reads it.
- **No learner id on events yet** (Phase 2).
- **No schema per kind.** Payloads are dicts; a typo in a key is found at replay time, not
  append time. A Pydantic model per kind would fix it cheaply.
- **Facts outside the log:** what the learner typed in the story (`story_turn`) and which
  exercises they have seen (`exercise.seen_count`). Chapter 2.3.

## 3.2 The projection (`backend/project.py`)

### What it does

`rebuild(conn)` deletes every derived table and recomputes it by replaying
`item_introduced` and `attempt` events:

```python
for _id, ts, kind, p in replay(conn, kinds=("item_introduced", "attempt")):
    if p.get("item_id") is None:          # grammar attempts: projected separately
        continue
    key = (p["item_id"], p["modality"])
    if kind == "item_introduced":
        state.setdefault(key, _blank(p.get("rung", 1), ts))
        continue
    s = state.setdefault(key, _blank(p.get("rung", 1), ts))
    grade = p.get("grade") or (fsrs.GOOD if p["correct"] else fsrs.AGAIN)
    s["memory"] = fsrs.review(s["memory"], grade, _elapsed_days(s["last_seen_at"], ts))
    ...rung promotion on a streak of 3, lapses on a miss...
    days = fsrs.next_interval(s["memory"], horizon_days=_horizon_days(ts))
    s["due_at"] = ts + days
```

Then `_project_grammar` does the same for attempts that carry a `grammar_point_id`.

### The two rules that make replay deterministic

1. **The projector reads only `event`.** Not the clock, not another table.
2. **Every interval is computed from the event's timestamp, never the wall clock.** So
   replaying the same log gives byte-identical state. This is the property the tests
   check (append, drop, rebuild, compare).

### Rungs

A rung is the kind of retrieval an item is at, per modality: 1 recognise (multiple
choice), 2 cued recall (first letter given), 3 production (type it from the English).
Three correct in a row at a rung (`PROMOTION_STREAK = 3`) moves the item up;
`MAX_RUNG_TEXT = 4` caps the text track. The comment says rungs 1 to 3, the constant says
4: a known inconsistency. Rungs 5 and 6 are reserved for audio.

Why rungs on top of FSRS: FSRS decides **when**; the rung decides **how hard the
retrieval is**. Recognition is not production (the intent says this explicitly), so an
item the learner can recognise is promoted to recall, then to production. That is the
"retrieval" and "desirable difficulty" mechanisms working together.

### `retrievability_on(conn, when)`

For every item with state, the probability of recall on a given date:
`fsrs.retrievability(elapsed_days_from_last_seen_to_when, stability)`. Summed, it is the
forecast of how much vocabulary the learner will have on exam day. This is the "honest
progress" number in the intent: skip three days and it falls.

### Cost, and why it matters

`rebuild` is O(number of events). It is called on every `Engine.start` ("recover anything
a previous crash left in the log") and every `Engine.finish`. With 105 events today it is
instant. At 60 days of 100 attempts a day it is 6,000 events, still fast. It would matter
at hundreds of thousands. The usual fixes, in order: incremental projection (apply only
events after the last projected id, which `replay(since_id=...)` already supports), then
snapshots. The plan says measure first (Phase 10).

The engine's `_tally` has the same shape and a bigger multiplier: it replays every
`attempt` in the whole log on every `next_question` and every `submit`, filtering to the
current session in Python. Today that is nothing; it is the first thing to fix if a session
ever feels slow.

## 3.3 FSRS-5 (`backend/fsrs.py`)

### Why FSRS and not SM-2

SM-2 (Anki's original algorithm) tracks one number per card, an ease factor, nudged by
hand-tuned constants. FSRS tracks two:

- **Stability S:** how many days until recall probability falls to 90%.
- **Difficulty D:** from 1 to 10, how hard this item is for this learner.

and derives the interval from an explicit forgetting curve. The reason specific to Jana,
from the docstring: the exam is on a fixed date, so the question is "what is the
probability this item is retrievable on 7 January?" SM-2 cannot answer that. FSRS can,
because retrievability is a function it exposes.

### The forgetting curve

```python
DECAY = -0.5
FACTOR = 19.0 / 81.0


def retrievability(elapsed_days, stability):
    return (1 + FACTOR * elapsed_days / stability) ** DECAY
```

A power law, not an exponential: real forgetting curves have a long tail. The constants
are chosen so that **R(S) = 0.9 exactly**: at `elapsed = S`, `1 + 19/81 = 100/81`, and
`(100/81)^-0.5 = 9/10`. That is what "stability" means: the number of days after which
recall falls to 90%.

### The interval

```python
def interval_for(stability, retention=0.9):
    return (stability / FACTOR) * (retention ** (1 / DECAY) - 1)
```

Solving `R(t) = retention` for t. At the default retention of 0.9 this reduces to
**interval = stability**. Raising desired retention shortens intervals (more reviews,
fewer lapses); lowering it lengthens them. `next_interval` clamps to between about ten
minutes and 365 days.

### The update rules

- **First review** with grade G (1 Again, 2 Hard, 3 Good, 4 Easy):
  `S0 = w[G-1]`, `D0 = w4 - e^(w5 * (G-1)) + 1`, clamped to [1, 10].
- **Next difficulty:** `ΔD = -w6 * (G - 3)`, damped linearly toward the edges,
  `D' = D + ΔD * (10 - D) / 9`, then mean-reverted toward the difficulty of an Easy first
  review with weight `w7`.
- **Stability after a successful recall:**
  `S' = S * (1 + e^w8 * (11 - D) * S^-w9 * (e^(w10 * (1 - R)) - 1) * hard_penalty * easy_bonus)`.
  Read the factors aloud in an interview; each is an idea:
  - `(11 - D)`: harder items grow stability more slowly.
  - `S^-w9`: already-stable memories grow proportionally less (saturation).
  - `e^(w10 * (1 - R)) - 1`: **the lower the retrievability at review time, the bigger
    the gain.** This is desirable difficulty in one term: recalling something you had
    nearly forgotten strengthens it more than recalling something fresh.
- **Stability after a lapse:**
  `S' = w11 * D^-w12 * ((S + 1)^w13 - 1) * e^(w14 * (1 - R))`, and never more than the
  old stability ("a lapse must never make a memory look stronger").

### A worked example (computed with the code, default weights)

| Step | Grade, elapsed | Stability after | Difficulty | Next interval |
|---|---|---|---|---|
| First review | Good | 3.17 days | 5.28 | 3.2 days |
| Second, on time | Good, 3.2 days | 11.13 | 5.27 | 11.1 days |
| Third, on time | Good, 11.1 days | 35.21 | 5.26 | 35.2 days |
| Instead: lapse at the third | Again, 11.1 days | 2.22 | 6.79 | 2.2 days |
| First review | Again | 0.40 | 7.19 | 0.4 days |

So three on-time successes take a word from 3 days to 35; one lapse sends it back to 2.
And at 30 days without review, a word with stability 11 has a 78% chance of recall.

### The weights

`DEFAULT_W` holds the 19 published FSRS-5 population priors. The docstring says they "get
refit against this learner's own log once there is enough history". That refit is not
built. FSRS's optimiser needs on the order of a thousand reviews to beat the defaults;
there are about a hundred events today. So the honest status: **default weights, refit
planned when the data exists.** Weights `w17` and `w18` (FSRS-5's short-term, same-day
stability terms) are in the tuple and never used.

### Deadline-aware scheduling

`next_interval(m, horizon_days=...)` pulls an interval back inside the days left before
the exam: a review scheduled for after the exam is worthless. It is written and tested,
and switched off (`project.DEADLINE_AWARE = False`), because turning it on early only
compresses intervals and spends review capacity for nothing. It becomes useful in the
last few weeks. This is a nice interview example of a feature deliberately built and
deliberately not enabled, with the reason in the code.

### What is weak about the FSRS use

- **Same-day reviews are treated as full reviews.** A new item needs two correct answers
  in its first session (`core.NEW_REPS = 2`), and every attempt is projected as an FSRS
  review with an elapsed time of minutes. A same-session success barely moves stability
  (good), but a same-session miss after a success is a full lapse: stability 3.17 drops to
  0.85. FSRS-5 handles same-day reviews with its short-term formula (w17, w18); this code
  does not.
- **Grades are binary in drills.** Typed drills record only Good or Again; Hard and Easy
  come only from self-graded flashcards. Latency is recorded and could separate a hesitant
  Good from a fluent one; it is ignored.
- **Story attempts feed the same curve.** A word produced in conversation is logged as an
  attempt at rung 2 or 3 and moves FSRS. That is the design (conversation is scheduled),
  but it mixes a context-rich, cued retrieval with a cold drill in one memory model.
- **No calibration check yet.** The brief's "Level 2 calibration" (does a predicted 80%
  recall actually come true 80% of the time?) is what would justify every number on the
  progress screen. The `mock_exam.predicted` column exists for it; nothing fills it.

## 3.4 The scheduler (`backend/scheduler.py`)

Small and deterministic: "No LLM, ever."

```python
NEW_PER_SESSION = 15  # new items introduced per day
TARGET_ITEMS = 40  # total distinct items in a session


def plan(conn, modality="text", at=None):
    reviews = due(conn, modality, TARGET_ITEMS, at)  # due_at <= now, oldest first
    room = max(0, TARGET_ITEMS - len(reviews))
    fresh = unseen(conn, modality, min(NEW_PER_SESSION, room))
    return reviews, fresh
```

- **Reviews always come before new material.** If forty items are due, nothing new is
  introduced. That is the right priority for retention: a new word learned while an old
  one decays is a net loss.
- **New items, easiest level first:** A1 before A2 before B1, items with a real gloss
  before placeholders, then by id.
- **Teachable:** an item is schedulable if it has an English gloss, a gender (article
  drill) or principal parts (conjugation drill). Glosses that start with `[` are
  placeholders and are never shown as translations: "a word is never given a made-up
  translation".

What it does not do: interleave by confusion (the `confusion_edge` table is empty),
balance modalities, or take the story day into account. Phase 5 makes the scheduler read
today's planned day, with FSRS reviews still blended in.

## 3.5 The session engine (`backend/core.py`)

### Choosing the task for an item

```python
def choose_task(gloss, gender, rung, principal_parts=None):
    if not has_gloss(gloss):
        if gender:
            return "article"  # ___ Tisch -> der
        if principal_parts:
            return "conjugation"  # Präteritum von abbiegen? -> bog ab
        return None
    return {1: "recognise", 2: "cued_recall", 3: "production"}.get(rung, "production")
```

The docstring's reasoning: 1,400 gender-annotated Wortliste nouns have no English gloss,
and drilling their article is "the single highest-yield German failure mode", so they are
useful on day one without translating anything.

### The engine

`Engine.start(conn)` rebuilds the projection, asks the scheduler for the plan, builds a
`Question` for each item (reviews need one correct answer, new items two), writes a
`session` row with the planned questions as JSON, and appends `session_started` and one
`item_introduced` per new item.

The important design choice: **the engine is stateless.** `_tally()` re-derives the
session's progress (asked, correct, per-item hits and asks) from the event log on every
call. Nothing about progress is cached in memory or in a mutable row. So a crash, a reload
or a second browser tab cannot desynchronise it, and `Engine.resume(session_id)` is just
"load the planned questions".

`next_question()` picks an outstanding item that was not asked in the last three slots
(`REQUEUE_GAP = 3`), so a miss is re-tested later rather than echoed back. An item
retires after enough hits or four asks (`MAX_ASKS_PER_ITEM = 4`: "a missed item must not
eat the whole session").

`submit(item_id, response, latency_ms)` grades deterministically, appends an `attempt`
with grade Good or Again, and reports whether the item retired.

**The answer never reaches the browser.** The question goes out with an id; `submit`
looks the answer up on the server by id. A `recognise` question sends options, one of
which is right, but not which.

## 3.6 The grader (`backend/grader.py`)

Deterministic string grading with tolerances chosen for a learner, not a spell checker:

- `normalize`: Unicode NFC, trim, casefold, punctuation to spaces, collapse whitespace.
- `grade_choice`: exact after normalisation.
- `grade_article`: exact; if the answer is not even an article, the note says "answer
  with der, die or das".
- `grade_written`: exact, or one of the gloss's listed alternatives ("clock / watch"), or
  equal after **umlaut folding** (`ä→a`, `ae→a`, `ß→s`), which counts as correct with a
  note showing the right spelling. The docstring's reason: "a learner who types
  `Woerterbuch` knows the word, and failing them teaches keyboard layout rather than
  German." A Levenshtein distance of one is still wrong, but the note says "one letter
  off".
- `grade_conjugation`: also accepts a separable verb typed prefix-first ("ab bog" for
  "bog ab"), but only for two words: "a reversed sentence is a wrong sentence".

**Interview point:** grading against a key is code, never a model. It is exact, free,
instant and testable, and the tolerances are pedagogical decisions written down in
docstrings. Where grading needs judgement (Schreiben, Sprechen, free-text corrections), a
model does it, and that output is schema-checked and, for the rewrite, syllabus-checked.

**A weakness to own:** umlaut folding is a deliberate leniency that can accept a real
error. `schon` and `schön` are different words (already, beautiful); folding makes them
equal. The note shows the right spelling, but the attempt is logged as correct. Whether
that is right is a pedagogy call; it is one of the things the `pedagogy-reviewer` agent
exists to question.

## 3.7 Questions an interviewer may ask here

- *Why is `item_state` a cache and not the truth?* Because the algorithm that computes it
  will change; the observations will not.
- *How would you change the scheduling algorithm in production?* Write the new
  projector, replay the log into a shadow table, compare due dates and the forecast
  against the old one, and switch. No data migration.
- *What happens if the process crashes between appending an attempt and updating
  state?* Nothing is lost: the attempt is in the log, and the next `Engine.start`
  rebuilds. (A test for exactly that crash is Phase 4.)
- *How would you know FSRS is working for this learner?* Calibration: bucket the
  predicted recall probabilities at review time and compare with the observed success
  rate in each bucket. If 80% predictions come true 60% of the time, refit or lower the
  desired retention.
- *Why not let a model decide what to review?* Because the question has a right answer
  that a formula computes exactly, testably and for free, and because "the app decides
  what to study" is a product principle that must be predictable.
