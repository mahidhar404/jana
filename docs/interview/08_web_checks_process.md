# 8. The web app, the checks and the process

## 8.1 The web app

### Shape

`web/` is a Vite 6 + React 19 + TypeScript 7 app, built into `backend/static/app/` and
served by FastAPI at `/app`. The source:

```
web/src/
  App.tsx, main.tsx, styles.css
  app/store.ts           zustand store
  design/motion.ts       animation constants
  lib/api.ts             typed client for the 50 routes
  lib/types.ts           response types (hand-written)
  lib/copy.ts            every user-facing string
  lib/speech.ts          Web Speech API: synthesis and recognition
  lib/glossary.ts, glyphs.ts
  ui/GermanText.tsx      German rendered with gender colour and word lookup
  features/
    episode/             the story: Episode, Episode3D, Stage3D, Transcript, rig/, beats/
    day/ActivityRack     today's activities
    vocab/Flashcards     FSRS self-graded cards
    grammar/Grammar      the four drill shapes
    exam/                Exam, Reading, Listening, Writing, Speaking, Checkpoint, shared
    journey/JourneyMap   the sixty-day map
    codex/Codex          every word collected
    me/Me                progress, the recall forecast
    shell/Shell          navigation
```

Dependencies: `react`, `react-dom`, `zustand`, `motion`, `three`, `@react-three/fiber`,
`@react-three/drei`, `@react-three/postprocessing`. Dev: `typescript`, `vite`,
`@vitejs/plugin-react`, types. **No test runner, no linter.** The web check is
`tsc --noEmit && vite build`.

### Design rules from BRAND and the memory notes

- **Gender has a colour.** der, die and das each have a colour used only for
  grammatical gender, so the article is learned by sight. (The `.waiting` indicator
  borrows der-blue as a UI accent, which BRAND forbids; a known issue.)
- **German stays on screen.** The transcript is the archive; the scene is the
  performance.
- **Every model-authored sentence carries its provenance**, so the learner knows whether
  they are reading Goethe's German or a model's, and an unchecked line is labelled.
- **The answer to a typed question is never in the browser.**

### Speech without a speech stack

Hören uses real clips where they exist and the browser's `speechSynthesis` otherwise;
Sprechen uses the browser's speech recognition. No ffmpeg or whisper in the request path.
The cost: Sprechen grades a browser transcript, so its score is indicative, and
synthesised dictation must send its text to the browser (to be spoken), which leaks the
answer of that one task type.

### The bugs that lose the learner's work (Phase 1)

1. **The story composer clears the line before the send succeeds.**
   `features/episode/Episode.tsx`, in `send`:
   ```tsx
   setBusy(true);
   setDraft("");                       // cleared here
   setFailed(false);
   try {
     const mine = await api.speak(said, day);   // if this fails...
     ...
   } catch {
     setFailed(true);                  // ...the typed line is already gone
   }
   ```
   A learner who writes a long German sentence and hits a network blip loses it. The fix
   is to clear the draft only after `api.speak` resolves.
2. **A flashcard grade that fails is dropped silently.**
   `features/vocab/Flashcards.tsx`:
   ```tsx
   await api.grade(card.item_id, value).catch(() => {});
   setDone((n) => n + 1);              // advances as if it was recorded
   ```
   The learner's review is lost and the FSRS state never learns it. The card advances as
   if it was saved.
3. **Load failures disguised as empty states.** `api.flashcards(...).catch(() =>
   setCards([]))` shows "no cards due" when the server failed. This is the UI version of
   the plausible-lie bug: a failure rendered as a confident, wrong statement.
4. **About fourteen silent catches** across `App.tsx`, `Grammar.tsx`, `Shell.tsx`,
   `Me.tsx`, `exam/shared.tsx`, `Listening.tsx`, `WordCard` and `Episode.tsx`. Some
   screens can load forever.

The fix is structural, not sixteen patches: a `useLoad` hook (loading, empty, failed
with retry), a `useAction` hook (a write that keeps its input until it succeeds and
offers retry), and a `StateMessage` component with failure copy that says what to do
next. Then a test per bug that fails before its fix. That is all of Phase 1.

### What the course review says the web app is missing

From UnderCover's web gap ledger: ESLint with typed rules and Prettier; vitest and
Testing Library with a coverage floor (80%, the three.js stage excluded); Playwright e2e
on the built app against a seeded database with a model stand-in at the OpenAI-compatible
endpoint and every provider key blanked; e2e specs for a story exchange, "no answer in
any browser-bound response", an unchecked line labelled and not spoken, a flashcard
grade surviving a reload, and a failed call keeping the draft. All in Phase 4.

And the API contract: `lib/types.ts` is hand-written, and routes return
`dict[str, Any]`, so nothing checks that the two agree. Phase 4 gives every route a
Pydantic response model (with no `answer` field on drill responses, by type), an
`operation_id`, and a contract test against the OpenAPI document; generating the
TypeScript types from OpenAPI is the natural next step.

## 8.2 The checks

`npm run check` runs everything, and lefthook runs it before every commit for the part
that changed:

| Check | Tool | Standard |
|---|---|---|
| Format | `ruff format --check` | The course's config |
| Lint | `ruff check` | The course's rule set, including bandit-style security rules (`S`) |
| Types | `pyright` | Clean |
| Tests | `pytest --cov` | 265 tests; coverage floor 80%, measured 84.4%, nothing excluded |
| Web types | `tsc --noEmit` | TypeScript 7 |
| Web build | `vite build` | Must build |

Test conventions (`docs/CODE_STANDARDS.md`, Tests): every test runs on a temporary
database, the stub model and no embedder; none needs the corpus; tests never call a
model. Notable test files:

- `test_invariants.py`: the event log refuses updates and deletes; dropping and
  rebuilding derived tables gives the same state.
- `test_german_is_checked.py`: every generation path runs the syllabus check.
- `test_boundaries.py` (agent): `agent/` imports nothing from `backend/`.
- `test_pure_modules.py`: the deterministic core makes no network call.
- `test_typed_answers.py`: answers to typed questions never appear in responses.
- `test_data_integrity.py`: regression tests for each plausible-lie bug (`gefahren`
  resolving to `Gefahr`; `fahren` showing `herunterfahren`'s principal parts).
- `test_retention.py`: FSRS and the review offsets.

Known test smells (STATUS): some tests call private helpers or insert into `item_state`
directly (bypassing the projection they should exercise), and one asserts a wall-clock
p99 inside the unit suite, which is flaky by construction.

### Claude Code's own guard rails

Because most code is written by an AI pair-programmer, the repo guards its invariants
against the agent as well as against people (`.claude/`):

- `hooks/guard-bash.sh`: refuses shell commands that would write to `event`, commit
  `data/`, or use `--no-verify`.
- `hooks/guard-invariants.sh`: refuses edits that write derived tables outside
  `project.py`, and refuses writing `.env`. Its comment: "A convention documented in
  CLAUDE.md can be forgotten mid-task. This cannot."
- `hooks/post-python.sh`: syntax-checks each edited Python file.
- `hooks/session-start.sh`: prints the live state of the database at the start of each
  session (events, items, exercises, clips, embeddings; whether the bundle is stale).
- `hooks/selftest.sh`: tests the hooks.
- `rules/`: rules that load with the files they cover (Python core, content generation,
  ingest, tests, web).
- Review agents: `architecture-reviewer` (persistence, scheduling, grading, module
  structure) and `pedagogy-reviewer` (anything the learner sees).
- Skills: `goethe-exam`, `german-pedagogy`, `jana-architecture`, `ship-check`,
  `add-exercise-type`.

**Interview angle:** this is "agent-maintained codebase" (Stage 8) in its first form.
The point to make: guard rails for an AI coding agent are the same as for a junior
engineer, but they must be mechanical, because the agent will follow the letter of a
written convention and can lose it in a long context. Hooks are mechanical. The next
step is the tiny eval split in the pre-commit hook, so a prompt change that breaks
correction fails the commit (Phase 13).

## 8.3 The process

`docs/PROCESS.md`, in short:

- **Plan before code.** Plans go in `docs/PLAN.md`. Each piece of work first answers the
  intent's two questions (which retention mechanism, still fun on day 60). Phases have
  verifiable success criteria as checkboxes.
- **Implement in order.** Per phase: build with tests; check every criterion; run
  `npm run check`; review; tick the plan and update STATUS; commit.
- **Review by a fresh agent** that did not write the code, with the code standards and
  the diff, "as a strict senior engineer deciding whether to merge". Learner-facing
  changes also go to the pedagogy reviewer; persistence, scheduling and grading to the
  architecture reviewer. (Mahi's standing instruction since 4 December: ask before
  starting any subagent, these reviews included.)
- **Evals gate prompt and model changes.** A change to an instruction, schema, model or
  the correction task is not done until the evals have run and the report has been read.
  A regression is fixed in the code, never in the cases.
- **Learning is a deliverable.** At the end of each brief stage: a 5 to 10 line summary,
  Mahi's explain-back in `docs/LEARNING.md` from memory, three questions, and a
  deliberate bug whose failure Mahi predicts before it runs.
- **Decisions are recorded** in `docs/DECISIONS.md`: the decision, the reason, the
  alternatives, and what would make us revisit it.
- **"Done" means run.** "Done means the command ran and its output was read; otherwise
  say 'written, not yet run'."

### Rules that hold everywhere

- `.env` holds live keys: never read, print or commit it.
- Never commit `data/`, course answer keys, Goethe material or the Wortliste.
- Never push without Mahi's separate, explicit yes.
- Never weaken an eval, a test or a threshold to get a green run.
- Mahi owns the eval cases, the scorer and the taxonomy; Claude drafts only when asked
  and marks drafts.

## 8.4 Questions an interviewer may ask here

- *How do you test a React app whose main feature calls an LLM?* Playwright against the
  built app, with a model stand-in served at the same OpenAI-compatible endpoint the real
  provider uses, every real key blanked, and a seeded database. The stand-in returns
  fixed replies, so the e2e test checks the product's behaviour (draft kept on failure,
  unchecked line labelled), not the model's.
- *How do you keep an AI coding agent from breaking invariants?* Write them down where
  the agent loads them (rules that load with the files), then make the important ones
  mechanical (hooks that refuse the edit or the command), then test the hooks.
- *What is your definition of done?* The check ran, its output was read, the change is
  reviewed by someone (or something) that did not write it, and for a model change, the
  evals ran.
