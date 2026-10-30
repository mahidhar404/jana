# Bugs that produced a rule

Grouped by class, because the class is what generalises.

## Class 1 — the confident wrong answer

The most expensive class here. Everything looks fine; the output is wrong.

- **Clip threshold too loose (0.72).** Asking for *"Wo ist die Touristeninformation?"*
  returned a real human saying something about touristic attractions, at 0.834. The
  learner would transcribe a different sentence than the one requested. → Measure the
  boundary; put the measurement in the comment; degrade to the boring fallback.
- **Structural fields validated as German.** English scaffolding keys (`why`,
  `instruction_en`) were checked against a German lexicon, rejected, and every exercise
  silently fell back to a template. Nothing errored — it was merely slow and repetitive.
  → `STRUCTURAL_KEYS`. **Silent degradation is worse than a crash.**
- **Prompt contradicted the validator.** `PERSONA` told the model to put English in the
  German field; the validator then rejected 100% of responses. → Two files disagreeing
  produces a total failure that neither file looks responsible for.
- **Session gating dropped production logging.** The tutor detected produced words but
  logged `attempts 0→0`. → `ensure_session()`.

## Class 2 — text encoding

- **macOS NFD filenames.** Globbing NFC `Lösungen.html` matched nothing. → `fold()`.
- **`casefold()` expands ß → ss.** `groß` stored raw never matched `größer` folded.
  → Fold both sides or neither.
- **Two-column PDF extraction** reads emission order, interleaving columns into
  garbage. → Disabled behind a flag; positional extraction is the real fix.

## Class 3 — name and type collisions

- **Route shadowed a module.** A route function named `grammar()` shadowed
  `import grammar` → `'function' object has no attribute 'due'`. Happened twice,
  once with `explain`. → Name routes `*_route` or by verb.
- **Grammar attempts crashed the projector.** They share the `attempt` kind but carry
  no `item_id`; the projector wrote a null key into `item_state`. → Skip nulls in the
  item loop and project grammar separately.

## Class 4 — the test was wrong

- `assertNotIn("a ", german)` matched inside `"Anna sucht"`. The code was correct.
  → Read the assertion before changing code. Assert on structure, not substrings.

## Class 5 — the flag that inverted the feature

- **whisper `-nt` suppressed timestamps**, producing 30-second chunks that the length
  filter then rejected entirely: **0 clips from 76 minutes**. → When output is
  empty rather than wrong, suspect a flag before suspecting the logic.
