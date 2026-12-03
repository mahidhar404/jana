---
description: Why Jana is built the way it is — event sourcing, the three-tier model routing, the derived-state contract, the corpus map, and the bugs that produced each rule. Use when changing structure, adding a module, debugging something that "should work", or asking why a decision was made.
when_to_use: Structural changes, adding a module or table, debugging behaviour that contradicts the code, or any question starting "why does Jana...".
---

# Why Jana is shaped this way

## The one idea

**The event log is the product; everything else is a projection.** `item_state`,
`grammar_state` and `confusion_edge` can be dropped and rebuilt from `event` alone.

This has already paid twice: a crashed session recovered with no recovery code, and the
placeholder scheduler was replaced with FSRS-5 without migrating a row. It is also what
makes the whole learner model auditable — a claim no competitor's black-box scheduler
can make.

Cost: every state change must be expressible as an event. That constraint is the price
and it is worth paying.

## Three-tier model routing

Split by **who can detect the error**, not by cost:

| Tier | Used for | Why |
|---|---|---|
| Plain code (~90%) | Scheduling, grading, matching | Deterministic, testable, instant. A model here adds only risk. |
| Local Ollama | Corrections, labels, low-stakes variation | Free, private, measured by `evals/`, and its output is checked anyway |
| Strongest remote | Authored German, Schreiben grading | The learner cannot detect subtly wrong German; the stronger model plus validation is the only safe path |

The remote is the first of Anthropic, OpenRouter and DeepSeek whose key is in `.env`
(`agent/models.py`), with Ollama as the fallback. Every call goes through
`backend/agent_service.py`; `agent/` holds the clients, instructions and schemas and
knows nothing of the backend.

Corollary: **a model call in the scheduler or the deterministic grader is a defect**,
however well it performs. The learner cannot check that work.

The full set of decisions, with alternatives and when to revisit, is
`docs/DECISIONS.md`; the rules that follow from them are `docs/CODE_STANDARDS.md`.

## Reference material

- **`reference/decisions.md`** — the standing decisions with their reasoning and their
  cost. Read before proposing a structural change.
- **`reference/bugs.md`** — bugs that produced a rule, and what class each belongs to.
  Read when something behaves impossibly; the answer is often already here.
- **`reference/corpus.md`** — what the 110 GB actually contains and which parts are
  usable. Read before ingesting anything.
