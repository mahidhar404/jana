---
paths:
  - "backend/story.py"
  - "backend/modules.py"
  - "backend/teile.py"
  - "backend/grammar.py"
  - "backend/tutor.py"
  - "backend/prefetch.py"
  - "backend/llm.py"
  - "backend/bank.py"
---

# Generating German

## The contract

Every German string a model produces passes `lexicon.check()` before a learner sees it.
There is no "this one is obviously fine" exception — the entire point is that a
beginner cannot tell, and neither reliably can we.

The chokepoint is `modules._generate_validated()`. New generators route through it
rather than calling `llm.authored()` directly. If a new shape genuinely cannot use it,
that is a signal the chokepoint needs extending, not bypassing.

## The two failure modes, and which one to prefer

| Failure | Consequence | Verdict |
|---|---|---|
| Validator rejects good German | A retry, then a template. Slower, duller. | **Acceptable** |
| Validator passes wrong German | The learner encodes an error and must unlearn it later at higher cost | **Never acceptable** |

Tune toward false rejections. This is the same asymmetry as `CLIP_MATCH_THRESHOLD`:
when uncertain, degrade to the boring correct thing.

## Structural fields

`STRUCTURAL_KEYS` exists because JSON from the model mixes German content with English
scaffolding — `why`, `instruction_en`, `answer`, `key`, `speaker`. Validating those
against a German lexicon rejects the exercise *for containing English*, which is what
those fields are for.

**When you add a field to a generated shape, decide immediately whether it is German
content or structure, and if structure, add it to `STRUCTURAL_KEYS` in the same edit.**
Forgetting this produces a silent 100% template-fallback rate: the feature appears to
work, is merely slow and repetitive, and nothing errors. It has happened twice.

## Prompts

Prompt text is code. It lives in a module constant, not inline in a function, and it
gets a comment when a line exists to fix a specific observed failure.

The prompt must never contradict the validator. `PERSONA` once instructed the model to
put English glosses in the German field, which the validator then rejected on every
call — a 100% failure rate produced by two files disagreeing.

## Cost and the bank

Generation is the expensive path — measured at 11.7 s against 8 ms cached. Anything
generated is worth persisting via `bank.save()`, which is idempotent on body JSON.
Never discard a validated exercise; the bank is what makes this affordable for more
than one user.
