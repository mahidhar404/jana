# Jana

A German instructor for Goethe-Zertifikat B1. Event-sourced, FSRS-scheduled, with
whisper-aligned real German audio. Python 3.14 + FastAPI + SQLite on the back,
Vite + React 19 + TypeScript on the front. Package manager is `uv`, never bare `pip`.

@intent/intent.md

---

## Commands

```bash
uv run uvicorn backend.web:app --port 8420   # the app
cd web && npm run build                    # REQUIRED after any web/src change
uv run python -m unittest discover -s backend/tests -t .
uv run python -m backend.project rebuild      # re-derive the learner model
uv run python -m backend.prefetch --want 4    # fill the exercise bank
```

FastAPI serves the **built** React output from `backend/static/app/`. An unbuilt change
does not appear in the browser — this has wasted debugging time more than once.

---

## The invariants

These are not style preferences. Breaking one is a bug even if tests pass.
Hooks enforce the first two; `.claude/rules/python-core.md` has the detail.

1. **`event` is append-only.** Never UPDATE or DELETE a row. DB triggers reject it.
2. **Derived tables are written only by `project.py`.** `item_state`, `grammar_state`
   and `confusion_edge` must be droppable and rebuildable from the log alone.
3. **No model call in the scheduling or deterministic-grading path.** Ever.
4. **No German reaches a learner unvalidated.** Everything generated goes through
   `lexicon.check()`. There is no exception for "obviously fine" strings.
5. **The browser never receives the answer to a typed question.** Enforced by a test.

---

## Behavioural rules

**Modify before creating.** The reflex to write `foo_v2.py` or `enhanced_foo.py`
instead of editing `foo.py` is wrong here every time. If a file needs replacing,
replace it.

**No silent fallbacks.** `except Exception: pass` and `return []` on error hide the
failure and produce confident wrong behaviour downstream. Fail loudly or handle
explicitly and say so. The two exceptions already in the codebase (`audio._embed`,
`audio.find_clip`) are deliberate and commented — match that bar or don't do it.

**Never claim done without running it.** "Implemented" means the command was executed
and the output was read. If it wasn't run, say "written, not yet run." A status that
turns out to be false is worse than no status, and it is this project's most
expensive recurring bug.

**Do not flip-flop under pushback.** If the user challenges a claim, re-verify by
running something. Then either hold the position with the evidence or correct it with
the evidence. Agreeing because the user sounded confident is how wrong answers
survive.

**Report failures verbatim.** Paste the actual error. Summarised errors lose the
detail that identifies the cause.

---

## Code style

Clean Code as practised in this repo — read a neighbouring module before adding one.

- Functions do one thing and are named for it. `_generate_validated`, not `_gen2`.
- **Comments explain *why*, never *what*.** The comment on `CLIP_MATCH_THRESHOLD`
  records the measurement that produced 0.95; that is the standard. A comment
  restating the code is deleted on sight.
- Constants at module top, in caps, with the reasoning attached when the value is
  non-obvious.
- Type hints on public functions. `from __future__ import annotations` at the top.
- No comment says "fixed" or "new" or "updated" — git records that.

**German in code:** identifiers and comments are English; only user-facing strings and
domain terms (`Wortliste`, `Teil`, `Hören`) are German. Test every UI component
against the longest realistic German compound, not against English placeholder text.

---

## Where knowledge lives

Do not restate any of this in CLAUDE.md — reference it, so there is one source of truth.

| Need | Where |
|---|---|
| Goethe B1 exam formats, scoring, the 15 Teile | skill `goethe-exam` |
| CEFR levels, i+1, FSRS parameters, why a drill is shaped as it is | skill `german-pedagogy` |
| Event sourcing, module boundaries, the corpus map, past bugs | skill `jana-architecture` |
| Pre-commit checks | skill `ship-check` |
| Adding a new exercise type end to end | skill `add-exercise-type` |

---

## Traps specific to this codebase

- **macOS filenames are NFD.** Globbing for `Lösungen.html` (NFC) matches nothing.
  Normalise both sides — `ingest/` has `fold()` for this.
- **`str.casefold()` expands ß → ss.** Comparing a folded string to an unfolded one
  silently never matches. Fold both sides or neither.
- **Grammar attempts share the `attempt` event kind but carry no `item_id`.**
  `project.py` must skip them in the item loop or it writes a null key.
- **Route function names shadow modules.** A route called `grammar()` shadows
  `import grammar`. This has broken the app twice. Name routes `*_route` or by verb.
- **Structural fields are English by design.** Keys like `why`, `instruction_en`,
  `answer`, `key` must not be validated as German — see `modules.STRUCTURAL_KEYS`.
- **The corpus subtitles are useless.** All 718 are English machine-ASR run over
  German audio. Never ingest them; this is why the whisper pipeline exists.
- **`data/` is not in git** and must never be committed — 110 GB corpus, a derived
  database, and clips cut from purchased course video.
