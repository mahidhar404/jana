# Process

`uv sync` and `npm install` at the repo root install everything, including the git
pre-commit hook. `npm run dev` starts the app on port 8420; `cd web && npm run dev`
serves the web app with hot reload on 5180, proxying the API to 8420.

`npm run check` runs every check:

- Python: ruff format and ruff, pyright, and pytest with 80% coverage
- Web: tsc and the Vite build, which also refreshes what FastAPI serves

The checks need no network, never read `.env` and never touch `data/jana.db`: tests use
a temporary database, a stub model and no embedder. The pre-commit hook runs the checks
for the part that changed on every commit.

## Planning

When asked to plan, write the plan to `docs/PLAN.md` (or `docs/PLAN_<NAME>.md` for a
named piece of work) and write no code.

- For each piece of work, first answer `intent/intent.md`'s two questions in one line
  each: which retention mechanism it strengthens, and whether it is still fun on day 60.
- Start with the design: the modules, what each is for, how they depend on each other.
  Check it against `docs/CODE_STANDARDS.md` before writing the phases. Describe model
  instructions by their goals, never as steps.
- Split the work into phases, usually 5 or 6, each building on the last.
- Give each phase success criteria you can verify yourself, as checkboxes: tests that
  pass, commands and their output, API calls and responses, pages checked in the
  browser, eval runs and their numbers.
- Say what each phase builds and why, and what was rejected, so Mahi can review it.
- Then stop and wait until asked to implement.

## Implementing

When asked to implement a plan, build every phase in order. For each phase:

1. Build it, with tests. While working, run only the tests for the code you are
   changing: `uv run pytest backend/tests/test_story.py --no-cov`.
2. Check every success criterion and fix what fails. Then run `npm run check` and fix
   what fails.
3. Review the phase's changes as below, and fix what the review finds.
4. Tick its criteria in the plan and update `docs/STATUS.md`.
5. Commit. The pre-commit hook reruns the checks; if it fails, fix and commit again.

When the last phase is done, review the whole branch against `main` the same way, fix,
commit, and report: what was built, what the reviews found, what changed because of them.

## Reviewing

The checks show the code works, not that it is fit to merge. Every change gets a review
before it is committed.

- The reviewer is a fresh subagent that did not write the code. Give it
  `docs/CODE_STANDARDS.md` and the diff, and ask it to review as a strict senior engineer
  deciding whether to merge.
- It checks every standard, in particular: one way to reach each service; modules that
  keep to their own job and do not borrow helpers; the framework's own way over
  hand-rolled code; functions that do one job; the invariants; failures that are shown
  rather than swallowed.
- Changes to learner-facing behaviour also go to the `pedagogy-reviewer` agent, and
  changes to persistence, scheduling or grading to the `architecture-reviewer`.
- Fix everything it would block the merge for. If you disagree with a finding, say so in
  the report rather than skipping it quietly.

## Evals

- A change to an instruction, a schema, a model or the correction task is not done until
  `uv run -m evals run --model ollama --k 5` has run and its report has been read.
- `uv run -m evals gate <run.json>` compares a run with the committed baseline. A
  regression on verified cases fails, and is fixed in the code, never in the cases.
- `uv run -m evals baseline <run.json>` commits a new baseline, only from a clean
  working tree and only when Mahi agrees.
- Running a remote model costs money: ask before any run that is not on Ollama.
- Ollama runs on Mahi's laptop (an M5 Pro with 24 GB). Run one local eval batch at a
  time unless asked otherwise; parallel batches heat the machine and skew the latency
  numbers.

## Working with Mahi

- Plan first; small steps; one reviewable change at a time.
- Keep to the current stage of `docs/BRIEF.md`. Work that belongs to a later stage is
  named as such and waits for Mahi's go.
- At the end of a stage of `docs/BRIEF.md`:
  - summarise it in 5 to 10 lines;
  - ask Mahi to write the explain-back in `docs/LEARNING.md` from memory;
  - ask him three questions about it;
  - propose one deliberate bug, and have him predict what will fail before it runs.
- Every non-obvious choice goes in `docs/DECISIONS.md`: the decision, the reason, the
  alternatives, and what would make us revisit it. So does every new dependency.

## Rules

- Add tests with each change. Tests never call a model.
- Never claim done without running it. "Done" means the command ran and its output was
  read; otherwise say "written, not yet run".
- Report failures verbatim.
- Under pushback, re-verify by running something, then hold or correct with evidence.
- Outside a plan, commit each change once it is checked and reviewed.
- Never use `git commit --no-verify`.
- Never lower a threshold, turn off a rule or exclude a file to get a green run. A rule
  that looks wrong is raised with Mahi. A suppression on one line says why, as
  `# noqa: S603 - fixed arguments, no shell` does.
- Keep `docs/STATUS.md` up to date.
- Never push.
