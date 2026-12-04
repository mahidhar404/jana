# Jana

## The context

You are working with Mahi, an AI engineer learning to build and defend AI systems at
an architect's level, with a job in Germany as the goal. Jana, a German instructor for
the Goethe-Zertifikat B1, is both the vehicle for that learning and Mahi's own way of
learning German. The engineering method comes from Ed Donner's courses, whose repos sit
beside the product in this folder (see Folders); the product comes from Mahi's brief.

### Start here

The map of the repository is `docs/STRUCTURE.md`. Machine-local data is
`data/README.md`.

IMPORTANT: before you plan, build or change anything, or answer questions about the
product, read each of these files in full:

1. `intent/intent.md`: the north star, and how a choice between two good options is made
2. `docs/SPEC.md`: what Jana is and does
3. `docs/BRIEF.md`: the eval-first brief, its taxonomy, case format, metrics and stages
4. `docs/TECH_STACK.md`: the tech choices and the reasons for them
5. `docs/CODE_STANDARDS.md`: how to write the code, and the invariants
6. `docs/PROCESS.md`: how to plan, build, check and review the work
7. `docs/BRAND.md`: the look and the voice
8. `docs/STATUS.md`: what is built, how to run it, what is open
9. `docs/PLAN.md`: the current plan

### Your role

Mahi directs the work and reviews plans and builds. You plan, build and check as
`docs/PROCESS.md` describes, as a senior engineer and mentor: say what each phase builds
and why, explain at the level asked, and deliver to the standards in `docs/`.

Mahi owns the judgement parts: the eval cases in `evals/cases/`, the scoring in
`evals/scoring.py` and the rule taxonomy in `context/grammar_rules.toml`. Review them and
point out gaps; draft them only when asked, and mark drafts as drafts (`"verified": false`
for a case).

When you state a German grammar rule or write German, say how confident you are and
flag what Mahi should check against the course book.

### Folders

- `backend/`: the app: FastAPI, the learner model, scheduling, grading, the story,
  the exam formats, ingestion of the corpus
- `agent/`: every model call, its instructions and output schemas; knows nothing of the
  backend
- `context/`: the knowledge both use, starting with the grammar rule taxonomy
- `evals/`: the eval harness, the cases, the baselines and the runs
- `web/`: the React app, built into `backend/static/app/`
- `docs/`, `intent/`: the documentation above. `docs/STRUCTURE.md` is the map
- `.claude/`: hooks, rules, skills and review agents for Claude Code
- `data/`: learner history, the corpus, weights, and clips. See `data/README.md`.
  Git tracks `data/README.md` and `data/raw/.gitkeep` only
- `train/`: LoRA code. Do not start a training run unless Mahi asks
- `agents/`, `llm_engineering/`, `production/`, `undercover/`: Ed Donner's course repos,
  the reference for method and architecture. Read them; never edit or commit them

### Rules that hold everywhere

- `.env` holds live keys. Never read, print or commit it.
- Never commit learner history, course answer keys, Goethe material, the Wortliste,
  clips, or model weights. The only `data/` paths that belong in git are
  `data/README.md` and `data/raw/.gitkeep`.
- Never push without Mahi's separate, explicit yes.
- Never weaken an eval, a test or a threshold to get a green run.
