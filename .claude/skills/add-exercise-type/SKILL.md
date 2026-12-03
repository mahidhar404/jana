---
description: End-to-end procedure for adding a new exercise or drill type to Jana — generation, validation, persistence, scheduling, API and UI, with the two mistakes that silently break it.
when_to_use: Adding a new exercise shape, Teil, drill format, or practice mode.
---

# Adding an exercise type

Follow in order. Steps 3 and 5 are where this silently goes wrong.

## 1. Decide what it teaches

Name the retention mechanism it strengthens — spacing, retrieval, encoding context, or
desirable difficulty. Then check it against the real exam format (skill `goethe-exam`).
If it strengthens none and matches no Teil, it is decoration; say so before building it.

## 2. Define the shape

A dict with an explicit contract. Decide **for each key** whether it is German content
or English structure. Write it down in the module before writing the generator.

## 3. Register the structural keys — do this now, not later

Add every English key to `agent.structured.STRUCTURAL_KEYS` **in the same edit** that introduces
them.

Skipping this does not raise. `lexicon.check()` sees English in a field it believes is
German, rejects the exercise, and the generator falls back to a template on every single
call. The feature appears to work, is merely slow and repetitive, and nothing in the
logs says why. This has happened twice.

## 4. Generate through the chokepoint

Route through `generation.generate()`. Do not call `agent_service` directly from the
module — that path skips the syllabus check, and the check is the product.

## 5. Persist it

Call `bank.save()`. It is idempotent on body JSON. A validated exercise that is
generated and discarded costs 11.7 s and buys nothing; banked, it serves in 8 ms and
amortises across every future learner.

## 6. Schedule it

Exercises are drawn for due items, not at random. Use `generation.due_words()` so the day's story
vocabulary is preferred and FSRS tops up the rest — that is what makes the modules
revolve around the story rather than running parallel to it.

## 7. Expose it

Add a route in `web.py`. **Name it `*_route` or after a verb** — a route function named
after its module shadows the import and produces
`'function' object has no attribute ...`. This has broken the app twice.

The route must not return the answer key. Grading is server-side, and a test enforces it.

## 8. Build the UI

New component in `web/src/components/`. Check it against the longest realistic German
compound, not English placeholder text. Then `cd web && npm run build` — without it the
browser serves the old bundle.

## 9. Test the invariant, not the wording

Assert that the shape is well-formed, that no answer leaks to the client, and that an
attempt produces an event the projector handles. Do not assert exact generated text; it
will change legitimately and the test will be deleted rather than fixed.

## 10. Verify

Run `/ship-check`. Report what ran and what did not.
