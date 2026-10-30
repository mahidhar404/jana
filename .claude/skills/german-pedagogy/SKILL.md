---
description: How people actually learn and retain a language, and how that maps onto Jana's mechanics — spacing, retrieval practice, comprehensible input at i+1, desirable difficulty, encoding specificity, and the CEFR levels. Use when designing an exercise, changing the scheduler, deciding what to show a learner, or judging whether a feature helps retention.
when_to_use: Designing or changing any drill, exercise shape, review interval, difficulty setting, or feedback message. Also when asked whether a proposed feature will actually help someone learn.
---

# How learning works here

Jana's job is retention, not coverage. Four mechanisms do the work; every teaching
decision should name which one it strengthens, and a feature that strengthens none is
decoration rather than pedagogy.

| Mechanism | The claim | Where it lives |
|---|---|---|
| **Spacing** | Reviewing just before forgetting builds durable memory; massed practice does not | `fsrs.py` |
| **Retrieval** | *Producing* an answer strengthens memory far more than rereading it | rungs 2–4, `transform`, `order` |
| **Encoding context** | A memory with a story attached has more routes back to it | `story.py` |
| **Desirable difficulty** | Effort during recall is the mechanism, not a side effect | i+1, no answer-peeking |

## The rules these produce

**Easy is usually wrong.** If a learner never hesitates, the interval is too short or
the rung too low. Struggling and succeeding is the point; struggling and failing is not.

**Recognition is not production.** Choosing *der* from three options and producing
*der* unprompted are different skills, and the exam tests the second. This is why a
grammar point is drilled four ways and why `order` exists.

**One unknown word, surfaced.** Comprehensible input works at i+1 — the learner
understands nearly everything and meets one new thing. Two unknowns is noise; zero is a
plateau. `TOLERATED_NEW_WORDS = 1` is this principle, and the new word is *labelled*
rather than hidden.

**Wrong German taught confidently is worse than no German.** It must be unlearned
later, which costs more than learning it correctly the first time. This asymmetry is
the whole justification for lexical validation.

**Feedback names the rule.** "Falsch" teaches nothing. "Dativ nach *mit*" teaches the
rule and attaches the error to something generalisable.

## Reference material

- **`reference/mechanisms.md`** — the effects in more depth: testing effect,
  interleaving, generation effect, encoding specificity, and what each implies for a
  concrete design decision. Read before changing scheduling or exercise shape.
- **`reference/cefr.md`** — what A1–B1 actually mean, what a B1 learner can and cannot
  do, and how to judge whether material is on-level. Read when writing content or
  setting difficulty.
