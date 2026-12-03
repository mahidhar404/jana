---
paths:
  - "backend/story.py"
  - "backend/modules.py"
  - "backend/teile.py"
  - "backend/grammar.py"
  - "backend/tutor.py"
  - "backend/prefetch.py"
  - "backend/generation.py"
  - "backend/agent_service.py"
  - "backend/bank.py"
  - "agent/**"
---

# Generating German

## The contract

Every German string a model produces passes `lexicon.check()` before a learner sees it.
There is no "this one is obviously fine" exception — the entire point is that a
beginner cannot tell, and neither reliably can we.

The chokepoint is `generation.generate()`, which calls `agent_service.write_exercise`
with the syllabus check attached. New generators route through it rather than calling
`agent_service` directly. If a new shape genuinely cannot use it, that is a signal the
chokepoint needs extending, not bypassing.

## The two failure modes, and which one to prefer

| Failure | Consequence | Verdict |
|---|---|---|
| Validator rejects good German | A retry, then a template. Slower, duller. | **Acceptable** |
| Validator passes wrong German | The learner encodes an error and must unlearn it later at higher cost | **Never acceptable** |

Tune toward false rejections. This is the same asymmetry as `CLIP_MATCH_THRESHOLD`:
when uncertain, degrade to the boring correct thing.

## Structural fields

`agent.structured.STRUCTURAL_KEYS` exists because JSON from the model mixes German content with English
scaffolding — `why`, `instruction_en`, `answer`, `key`, `speaker`. Validating those
against a German lexicon rejects the exercise *for containing English*, which is what
those fields are for.

**When you add a field to a generated shape, decide immediately whether it is German
content or structure, and if structure, add it to `STRUCTURAL_KEYS` in the same edit.**
Forgetting this produces a silent 100% template-fallback rate: the feature appears to
work, is merely slow and repetitive, and nothing errors. It has happened twice.

A key that is structure in most shapes but German in one is passed to
`generation.generate` as `german_keys`: every grammar drill's `answer` is a German
sentence the learner is shown, so `grammar.GERMAN_KEYS` checks it.

## Prompts

Prompt text is code. The tasks in `agent/` keep their instructions as files in
`agent/instructions/` with a Pydantic schema for the output; the exercise prompts still
inline in `modules.py`, `teile.py` and `grammar.py` are to move there (`docs/PLAN.md`).
An instruction states the goal and what a good answer looks like, never steps, and a
line that exists to fix an observed failure says so.

A change to an instruction or a schema is not done until the evals have run on it
(`docs/PROCESS.md`, Evals).

The prompt must never contradict the validator. `PERSONA` once instructed the model to
put English glosses in the German field, which the validator then rejected on every
call — a 100% failure rate produced by two files disagreeing.

## Cost and the bank

Generation is the expensive path — measured at 11.7 s against 8 ms cached. Anything
generated is worth persisting via `bank.save()`, which is idempotent on body JSON.
Never discard a validated exercise; the bank is what makes this affordable for more
than one user.
