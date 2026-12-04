# Jana

@AGENTS.md

@intent/intent.md

## Commands

```bash
npm run dev                                     # the app on http://127.0.0.1:8420
npm run check                                   # every check; the pre-commit hook runs it too
uv run pytest backend/tests/test_story.py --no-cov   # one file while working
uv run -m evals run --model gemma --k 5         # the correction evals; or --model deepseek
```

The directory map is `docs/STRUCTURE.md`. Machine-local files are `data/README.md`.

FastAPI serves the **built** web app from `backend/static/app/`. A change in `web/src/`
does not appear until `npm run check:web` (or `cd web && npm run build`) has run.

## What Claude Code adds here

- **Hooks** in `.claude/hooks/`: `guard-bash.sh` blocks commands that would break an
  invariant (writing to `event`, committing `data/`, `--no-verify`); `guard-invariants.sh`
  blocks edits that would; `post-python.sh` syntax-checks each edited Python file;
  `session-start.sh` prints the live state of the database. `selftest.sh` tests them.
- **Rules** in `.claude/rules/` load with the files they cover: the Python core, content
  generation, ingest, tests and the web app.
- **Review agents**: `architecture-reviewer` for persistence, scheduling, grading and
  module structure; `pedagogy-reviewer` for anything the learner sees.
- **Skills**:

| Need | Skill |
|---|---|
| Goethe B1 formats, scoring, the 15 Teile | `goethe-exam` |
| CEFR, i+1, FSRS, why a drill is shaped as it is | `german-pedagogy` |
| Event sourcing, module boundaries, the corpus map, past bugs | `jana-architecture` |
| The checks before saying done or committing | `ship-check` |
| A new exercise type, end to end | `add-exercise-type` |
