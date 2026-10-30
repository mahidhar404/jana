---
description: The Goethe-Zertifikat B1 exam — its four modules, fifteen Teile, timings, item counts and scoring. Use when building or changing any exam-format exercise, when deciding what an exercise should look like, or when checking that a generated task matches the real format.
when_to_use: Building or modifying Lesen/Hören/Schreiben/Sprechen exercises, adding a Teil, writing a mock exam runner, or answering questions about what the real exam asks for.
---

# Goethe-Zertifikat B1

The exam is the specification. When a generated exercise and the real format disagree,
the real format wins — practising a shape that will not appear wastes the learner's
scarcest resource.

## Shape of the whole exam

Four modules, **100 points each, 60 to pass**. They are *modular*: each can be sat and
retaken independently, which is why this codebase treats them as separate tracks
rather than one score.

| Module | Time | Teile | Where implemented |
|---|---|---|---|
| Lesen | 65 min | 5 | `modules.py`, `teile.py` |
| Hören | ~40 min | 4 | `modules.py`, `teile.py`, `audio.py` |
| Schreiben | 60 min | 3 | `modules.py`, `teile.py` |
| Sprechen | ~15 min | 3 | `modules.py`, `teile.py` |

## The rule that matters most

**Each Teil is its own interaction, not a re-skin of a quiz.** Lesen Teil 3 matches
seven situations against ten advertisements; Hören Teil 4 assigns statements to
speakers in a discussion. Rendering both as four-option multiple choice trains
recognition the exam does not test.

## Reference material

Load only what the current task needs:

- **`reference/formats.md`** — all fifteen Teile: what the learner sees, item counts,
  answer types, how many times audio plays. Read this before building or changing any
  exam exercise.
- **`reference/scoring.md`** — points per module, the Schreiben and Sprechen assessment
  criteria, and how to derive a defensible readiness estimate. Read this when working on
  grading, mock exams, or the readiness score.
