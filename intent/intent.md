# Intent

> The current north star. When two reasonable options exist, this file decides.
> Everything in `.claude/` — rules, skills, hooks, agents — serves what is written here.

---

## The intent, in one sentence

**Make learning German feel good enough to do daily, and make what is learned stick
for years rather than for the session.**

Those are two goals and they are in tension roughly half the time. When they conflict,
**retention wins** — a delightful app that teaches nothing is a game, and there are
better games. But the tension must be resolved *deliberately* each time, never by
defaulting to the joyless option and calling it rigour.

---

## What "retention" means here, concretely

Not "the user felt like they learned something." Retention is measurable and this
project already measures it:

- A word is retained if FSRS retrievability for it on **exam day** is above threshold.
- A grammar point is retained if it survives a `transform` and an `order` drill, not
  just a `cloze` — recognition is not production.
- The honest test is the **monthly mock under timed conditions**. Everything else is
  a proxy, and proxies drift.

Four mechanisms do the actual work. Every retention decision should name which one
it is strengthening:

| Mechanism | What it is | Where it lives |
|---|---|---|
| **Spacing** | Review at expanding intervals, just before forgetting | `fsrs.py`, `scheduler.py` |
| **Retrieval** | Producing the answer, not recognising it | rungs 2–4, `transform`, `order` |
| **Encoding context** | A memory with a story attached has more retrieval routes | `story.py` |
| **Desirable difficulty** | Effort at recall is what builds stability | i+1, no answer-peeking |

A feature that strengthens none of these four is decoration. It may still ship — see
below — but it must be honest about being decoration.

---

## What "fun" means here, concretely

Fun is **not** points, streaks, confetti, or a cartoon owl expressing disappointment.
Those are extrinsic motivators; they work until the day they don't, and they teach the
learner to optimise the metric instead of the language.

The four things that actually make this enjoyable:

1. **Narrative pull.** You want to know what happens to the character tomorrow. This is
   the strongest hook in the product and it is free, because the story is *also* the
   encoding context. Fun and retention point the same direction here — build there first.
2. **Visible competence.** The moment a sentence parses without translating it word by
   word. Surface those moments; they are the real reward.
3. **Honest progress.** A number that can go down is believed. A number that only rises
   is noise, and the learner knows it.
4. **Absence of friction.** No waiting, no confusing state, no lost work. Most perceived
   "unfun" in software is latency and confusion wearing a costume.

**Test for any proposed fun feature:** would it still be fun on day 60, when the novelty
is gone and the learner is tired? Streaks fail that test. Wanting to know what happens
next in the story passes it.

---

## Decisions this intent forces

- **The story is the centre, not a feature.** It is the one place where the two goals
  agree completely. Vocabulary, grammar and exam drills orbit it.
- **No dishonest metrics.** If skipping three days should hurt the projection, it hurts
  the projection.
- **Latency is a pedagogy bug, not a performance nit.** An 11-second wait breaks the
  retrieval attempt it interrupts. This is why the exercise bank exists.
- **Never show unvalidated German.** A subtly wrong sentence taught confidently is
  negative retention — it must be unlearned later, at greater cost than learning it right.
- **One unknown word, surfaced.** i+1 is comprehensible input. Two unknown words is noise,
  zero unknown words is a plateau.
- **The app decides what to study.** Choosing one's own curriculum is the thing learners
  are worst at, and the choice itself is friction.

## What this intent rules out

- Streak counters, leaderboards, lives, gems, and loss-aversion mechanics.
- Any generated German that reaches the learner without lexical validation.
- Features that demo well and are never opened twice.
- Breadth added while existing surfaces are still shallow.

---

## How to use this file

Before building anything, answer two questions in one line each:

1. **Which of the four retention mechanisms does this strengthen?**
   (If none — say so honestly, and justify it as friction-removal or as fun.)
2. **Is it still fun on day 60?**

If a proposal cannot answer both, it is not ready to build. If it answers both and still
feels wrong, the intent may be wrong — change this file rather than quietly ignoring it.

---

## Change log

Intent is allowed to change. It is not allowed to change silently.

| Date | Intent | Why it changed |
|---|---|---|
| 2026-08-28 | Pass Goethe B1 on 7 January 2027 | Founding goal; the exam was the entire spec |
| 2026-09-02 | **Make learning fun; maximise retention** | Scope moved from a personal exam tool to a public product. The exam remains the *measuring instrument* — it is the only objective test of whether retention actually worked — but it is no longer the goal. |
