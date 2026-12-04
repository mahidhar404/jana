# Structure

Where Jana lives, and who owns each tree. Module behaviour is
[`TECH_STACK.md`](TECH_STACK.md). Why a choice was made is
[`DECISIONS.md`](DECISIONS.md). How to change the code is
[`CODE_STANDARDS.md`](CODE_STANDARDS.md). What the product is for is
[`../intent/intent.md`](../intent/intent.md).

This file describes the tree on `cursor/team-staff-structure-4ef1`, cut from
`origin/main` at `478f511`. It was not merged to `main`. The hour
orchestrator, the project-manager handoff, the Codex lock, the data-science
notes, and the NPC and product edits were still in flight, and this branch
does not contain their commits. Rebase onto `main` after they land. The
overlap with those branches is the pointer added to `README.md` and
`CLAUDE.md`.

## Root

These stay at the root because a tool or a person looks for them there.

| Path | Why it is here |
|---|---|
| `README.md` | the product, in one screen |
| `AGENTS.md` | how a person or an agent works in this repo |
| `CLAUDE.md` | Claude Code and Cursor load it from the root. It includes `AGENTS.md` and `intent/intent.md`. |
| `LICENSE` | MIT for the code in git |
| `intent/intent.md` | the north star. It is not under `docs/` because it governs the docs. |
| `pyproject.toml`, `uv.lock` | Python, uv |
| `package.json`, `package-lock.json`, `lefthook.yml` | `npm run check` and the pre-commit hook |
| `conftest.py` | pytest fixtures: temporary Chroma, temporary read model, stub model |
| `.env.example` | the shape of `.env`. `.env` itself is never read into a commit and never printed. |

`agents/`, `llm_engineering/`, `production/`, and `undercover/` are Ed
Donner course checkouts. Each has its own `.git`. They are gitignored.
Read them. Do not edit them and do not commit them.

## Packages

```
intent/          product constitution
context/         files both sides read; imports nothing in this repo
agent/           model clients, instructions, schemas; no import of backend or evals
backend/         the app; reaches agent/ only through agent_service.py
evals/           harness; may import agent and context; bakeoff.py also imports backend
train/           LoRA tooling; may import backend, agent, and evals. Not started.
web/             React app, built into backend/static/app/
```

`agent/tests/test_boundaries.py` holds the arrows. `context/` is imported by
`agent/tasks.py` (rule ids) and `evals/cases.py` (a case must name a rule
that exists). `backend/` does not import `context`, `evals`, or `train`.

| Package | Owns |
|---|---|
| `backend/store.py` | the only writer of `data/chroma/` |
| `backend/readmodel.py`, `backend/db.py` | the SQL read model, built from Chroma and deleted at exit |
| `backend/events.py` | append to the `events` collection, then mirror |
| `backend/project.py` | the only writer of derived tables |
| `backend/agent_service.py` | the only backend module that imports `agent` |
| `backend/generation.py` | the only way practice material is generated |
| `backend/lexicon.py`, `grader.py`, `fsrs.py`, `scheduler.py`, `core.py` | no model call |
| `backend/storyplan.py` | the hand-written 60-day spine |
| `backend/storyline.py` | the offline workshop: write, check, judge, keep |
| `backend/story.py` | playing a day |
| `backend/web.py` | HTTP. Routes are `*_route` or a verb, never a module name. |
| `backend/session.py` | the same session in the terminal |
| `backend/ingest/` | one-shot load of the corpus. `uv run python -m backend.ingest` and `uv run python -m backend.ingest.clips` |
| `backend/migrate_chroma.py` | one-shot copy from the archived SQLite into Chroma |
| `agent/models.py` | DeepSeek, then Gemma. Ollama is not a generation provider. |
| `agent/instructions/*.md` | one instruction per task. NPC and story wording live here. |
| `agent/tasks.py` | one function per task |
| `agent/storyteller.py` | tool loop for story days. Validation is passed in, so this file does not import `backend`. |
| `context/grammar_rules.toml` | Mahi's rule taxonomy |
| `context/story.md` | the exported sixty-day text. Regenerate with `uv run python -m backend.storyline export`. Do not hand-edit it to "improve" a day. |
| `evals/cases/` | Mahi's cases. Unverified cases are not a regression gate. |
| `evals/baselines/` | committed scores. `ollama-gemma4-12b-mlx.json` is the correction baseline. `bakeoff-v1.jsonl` is the first syllabus bake-off, kept so later runs do not append into the package. |
| `evals/runs/` | gitignored run output, including `bakeoff.jsonl` |
| `train/` | `dataset`, `base_model`, `run`, `gate`, `nightly`. Code only. No adapter is promoted. `pyright` does not include this package (mlx). pytest and ruff do. |
| `web/src/features/` | `journey`, `episode`, `codex`, `day`, `exam`, `grammar`, `vocab`, `me`, `shell` |
| `web/src/lib/api.ts` | the only way the browser talks to the backend |
| `web/src/lib/copy.ts` | interface strings |

`backend/store.py` and `backend/agent_service.py` import each other. The
uses are inside functions, so the process starts. [`CODE_STANDARDS.md`](CODE_STANDARDS.md)
§9 still says imports do not cycle. Splitting that cycle changes the live
model path; it is left for a pass that owns `agent_service.py`.

## docs/

[`README.md`](README.md) is the index. Live product and engineering docs sit
in this directory. `review/` is the archive: the course ledgers, ship
reviews, the v1 checklist (`PLAN_v1_superseded.md`), and the superseded
production-architecture plan. `interview/` is a study guide written against
an earlier commit. `PLAN_REBUILD.md` is the reasoning behind the live
`PLAN.md`.

## data/

[`../data/README.md`](../data/README.md) is the contract. Short version:
`chroma/` and `archive/` are learner history and are not in git. `models/`,
`train/`, `raw/`, `clips/`, and `work/` are weights, derived training data,
or purchased media, and are not in git. The only tracked paths are
`data/README.md` and `data/raw/.gitkeep`.

## .claude/

Hooks, rules, skills, and review agents for Claude Code. `hooks/guard-bash.sh`
refuses a command that would mutate the event log, print `.env`, delete
`data/raw`, `data/clips`, `data/chroma`, or `data/archive`, force-push, skip
the pre-commit hook, or stage anything under `data/` other than the two
tracked paths. `hooks/selftest.sh` exercises the hooks.

## Who edits what

Mahi directs judgement. The split below matches the 4 December handoff on
`cursor/team-pm-handoff-c6eb` (not in this commit). `docs/HANDOFF.md` on that
branch is the assignment; this table is the directory view.

| Tree | Who changes it |
|---|---|
| `intent/intent.md`, `evals/cases/`, `evals/scoring.py`, `context/grammar_rules.toml` | Mahi. Others may point at gaps. |
| `context/story.md`, another `storyline improve`, starting `train/` | Mahi. Do not do these in parallel. |
| `backend/` behaviour, the API, the store | Developer |
| `web/src/` screens and copy, except tests | Product |
| `agent/instructions/npc.md`, `story_day.md`, `story_bible.md`, `story_judge.md`, `story_compare.md` | the NPC / story work. A structure pass only moves a file if it must, and this pass did not. |
| `evals/` harness and measurements | AI / data |
| tests, and a fresh `npm run check` written down | Tester |
| `docs/PLAN.md`, `docs/STATUS.md`, `docs/HANDOFF.md` | Project manager |
| `docs/STRUCTURE.md`, `data/README.md`, the ignore rules | whoever is keeping the map true |

## Checks

`npm run check` is ruff, pyright, pytest at 80% coverage, then the web
typecheck and Vite build. lefthook runs the Python half when Python files
are staged and the web half when `web/` is staged. `npm run dev` serves
`backend/web:app` on port 8420 from the built bundle in
`backend/static/app/`.

## Left in place

- The `store` / `agent_service` import cycle, above.
- Locked days can still be opened by `GET /api/story?day=N`. That is
  developer work on `backend/web.py` and `backend/story.py`, not a move.
- `train/` stays out of pyright until mlx is typed or the include list grows
  a stub. Do not run `train.nightly`.
- `web/src/features/activities/` is an empty directory on machines that
  still have it. Git does not track it. Remove it locally; do not put a
  feature there without a product decision.
- `docs/DATA_SCIENCE_NOTES.md` is on `cursor/team-data-notes-a47c`, not in
  this commit. Add it to the live table in `docs/README.md` when it merges.
