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

## Where a model is allowed

Split by **who can detect the error**, not by cost. Scheduling, grading and
matching are plain code (`fsrs`, `scheduler`, `grader`, `lexicon`, `core`).
A model call there is a defect, however well it performs: the learner cannot
check that work.

Every other task tries DeepSeek, then Gemma on this Mac (`agent/models.py`,
`PREFERENCE`). Ollama serves embeddings (`nomic-embed-text`). Both language
models speak the OpenAI chat API. Every call goes through
`backend/agent_service.py`. `agent/` holds the clients, instructions and
schemas and does not import `backend`.

The directory map is `docs/STRUCTURE.md`. The decisions, with alternatives and
when to revisit, are `docs/DECISIONS.md`. The rules that follow from them are
`docs/CODE_STANDARDS.md`.

## Reference material

- **`docs/STRUCTURE.md`** — the directory map and who owns each tree. Read before
  moving files.
- **`reference/decisions.md`** — the standing decisions with their reasoning and their
  cost. Read before proposing a structural change. Where that file and
  `docs/DECISIONS.md` disagree, `docs/DECISIONS.md` wins.
- **`reference/bugs.md`** — bugs that produced a rule, and what class each belongs to.
  Read when something behaves impossibly; the answer is often already here.
- **`reference/corpus.md`** — what the 110 GB actually contains and which parts are
  usable. Read before ingesting anything.
