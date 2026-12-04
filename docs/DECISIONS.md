# Decisions

Each entry: the decision, the reason, the alternatives, and what would make us revisit it.

## The event log is the product; scheduler state is a projection

- **Reason.** The scheduling algorithm will be replaced. When it is, the log replays and
  the learner model re-derives from day one. It has paid for itself twice: a crashed
  session recovered with no recovery code, and the placeholder scheduler was swapped for
  FSRS without migrating a row.
- **Alternatives.** Storing current state only, which destroys that option silently.
- **Revisit.** Never for the log. The projection can change freely.

## FSRS rather than SM-2

- **Reason.** The brief named SM-2 for being simple to understand. FSRS was already
  built, tested and in use, and its forecast of recall on exam day is the honest
  progress number the intent asks for.
- **Alternatives.** SM-2, which has no retrievability to forecast with.
- **Revisit.** If Mahi wants SM-2 for the explain-back. It would be a new projection over
  the same log.

## No agent framework

- **Reason.** Every task is one structured call, or one call retried with feedback. A
  framework would add a graph and a runtime around what is a function. This follows the
  courses' rule: the simplest thing that works.
- **Alternatives.** LangGraph or the OpenAI Agents SDK, both used in the course repos
  for multi-step agents with tools.
- **Revisit.** When a task needs tools, several steps chosen by the model, or a pause for
  a human.

## OpenAI SDK for OpenAI-compatible providers; Anthropic SDK for Claude

- **Reason.**
  - Ollama, DeepSeek and OpenRouter all speak the OpenAI API, so one adapter covers them.
  - Claude goes through its own SDK, which supports structured output natively and is
    the supported way to call it.
- **Alternatives.** LiteLLM. Raw HTTP, as the old `llm.py` did.
- **Revisit.** If a provider needs features neither SDK has.

## Ollama with reasoning off for the correction task

- **Reason.** gemma's hidden reasoning used the whole token budget and truncated the
  JSON. Measured: 2.6 s and a broken reply with it on, 0.3 s and a valid one with it off.
- **Alternatives.** A bigger token budget, which only moves the truncation.
- **Revisit.** If a reasoning model scores better on the evals at acceptable latency.

## The rule taxonomy in TOML

- **Reason.** `tomllib` is in the standard library; the taxonomy is data that Mahi edits
  and that both the instruction and the case validation read.
- **Alternatives.** Hard-coding it in the brief, where code cannot read it; YAML, which
  needs a dependency.
- **Revisit.** If the taxonomy grows structure TOML expresses badly.

## An `OTHER` rule beside the brief's taxonomy

- **Reason.** A real error outside the taxonomy needs somewhere to go. Otherwise the
  model either forces it into a wrong rule or reports no error.
- **Alternatives.** Leaving such errors unlabelled.
- **Revisit.** Mahi decides; drafted by Claude and not yet approved.

## pytest rather than unittest; argparse rather than Typer

- **Reason.**
  - pytest is what the course repos use, and its fixtures carry the stub model.
  - The older unittest classes still run under it.
  - argparse is in the standard library, and the CLIs here have a handful of flags.
- **Alternatives.** The brief's Typer.
- **Revisit.** When a CLI grows subcommands enough to want Typer's help output.

## pyright rather than mypy; npm scripts and lefthook rather than a Makefile

- **Reason.** The course's checks: one `npm run check` for Python and the web app, run by
  lefthook before every commit.
- **Alternatives.** The brief's mypy and Makefile.
- **Revisit.** No reason expected.

## Flat top-level packages rather than `src/jana/`

- **Reason.** The brief's `src/` layout predates the split into `backend/`, `agent/`,
  `context/` and `evals/`, which mirrors the course's final build. Each is a package
  whose boundary a test holds.
- **Alternatives.** One `src/jana/` package with the same modules inside.
- **Revisit.** If Jana is published as a library.

## Chroma as the only store (4 December 2026, Mahi; replaces the next entry)

- **Decision.** Everything lives in one Chroma database at `data/chroma/`: the content
  (words, word forms, clips, grammar, exercises), the learner's event log and the memory
  of everything before the reset. SQLite is retired. Written by `backend/store.py` only.
- **Reason.** One workspace that DeepSeek and the local Gemma model both recall from by
  meaning, with nothing outside it to keep in step.
- **What it costs, and how the design answers it.**
  - No transactions and no constraints beyond the id. Answered by one writing module and
    by append-only enforced in code for `events`, `memory`, `story_runs` and `model_calls`.
  - No joins, counts or ordered queries. Answered by a **read model** (CQRS): at start
    each process builds a SQL copy from Chroma (`backend/readmodel.py`, about one second
    for 16,000 records), replays `events` into progress, answers the app's queries from
    it, and deletes it at exit. Writes go to Chroma first and are then mirrored. The
    first plan was to rewrite the 21 SQL-reading modules as Python over replayed events;
    the read model kept their tested queries and changed only the seven places that
    write. Decided 4 December 2026 while doing Step 3.
  - Chroma's persistent client stores its own data in a SQLite file inside
    `data/chroma/`. "No SQL" is true of Jana's code, not of the bytes on disk; worth
    saying plainly in an interview.
  - Exact membership (the vocabulary check) is not a vector question. The word forms are
    stored in Chroma and loaded into a set in memory at start.
- **Alternatives.** Keep SQLite for the event log and use Chroma for recall only (the
  conventional split, easier to defend for transactional state); LanceDB; Qdrant.
- **Revisit.** A second learner or a second writing process; a log too long to replay at
  start (measure it); a need for atomic multi-record writes.

## The story is written before the learner arrives, by an agent, and judged (4 December 2026)

- **Decision.** The sixty days are generated offline (`backend/storyline.py`): DeepSeek
  writes a bible (cast, places, sixty outlines) inside a hand-written spine
  (`backend/storyplan.py`: acts, a Goethe topic and a beat per day), then each day with
  tools over Chroma (agentic RAG, `agent/storyteller.py`). Each day is checked in code
  and scored by DeepSeek as a judge on eight anchored criteria. A rerun writes a
  challenger and keeps it only if it beats the stored day. All drafts and verdicts are
  kept in `story_runs`.
- **Reason.** Mahi asked for a story that improves with repeated runs. Writing ahead also
  makes a day open instantly, and its German is checked before anyone reads it.
- **Costs and guards.**
  - A judge from the same model as the writer prefers its own style. The guards are the
    computed checks (the German and the cast are not left to the judge) and a
    head-to-head asked in both orders, which cancels position bias. A judge from another
    model family would be stronger. Gemma could be one if it is served again.
  - The rubric and weights are a draft by Claude, for Mahi to review, like the eval
    cases.
  - About 60,000 input tokens per day written, so a full pass costs well under a dollar
    on DeepSeek.
- **Alternatives.** Generate each day live when the learner opens it, which is slower
  and unjudged. Hand-write all sixty days, which is the best quality but is not what
  Mahi asked for. A plain RAG pipeline (retrieve once, then write) is cheaper, but the
  model cannot look up what it finds it needs.
- **Revisit.** If the judge's scores stop separating good days from bad ones (check by
  reading the lowest and highest), or a second model is available to judge.

## DeepSeek and a fine-tuned Gemma only (4 December 2026, Mahi)

- **Decision.** DeepSeek serves every call, tool calls included. Gemma runs on this Mac and
  is retrained with LoRA (`mlx-lm`) as the learner progresses; a new adapter is kept only
  if the evals score it at least as well as the current one. Claude and OpenRouter removed.
- **Reason.** One strong remote model to build on, one local model to own and improve.
  DeepSeek's checked outputs are the teacher data Gemma learns from.
- **What it costs.** Everything the learner types now goes to DeepSeek's API, off this
  machine. The clips come from purchased course video and Goethe material, so an adapter
  trained on them is for this machine only and is never published. A small daily dataset
  can make the model worse; the eval gate is the guard.
- **Revisit.** If Gemma matches DeepSeek on a task in the evals, that task moves to Gemma.

## Embeddings in SQLite, searched by exact cosine (superseded 4 December 2026)

- **Reason.**
  - About 40k vectors at most: brute force is single-digit milliseconds and exact.
  - One store, one backup, one transaction boundary.
  - The table has the shape pgvector wants.
- **Alternatives.** Chroma, Qdrant, Pinecone: a second store to keep consistent.
- **Revisit.** Past about 100k vectors, or when a second process writes concurrently.

## Real recordings first, synthesis last

- **Reason.** Whisper-aligned clips of human German are served only for a near-exact
  match. The threshold of 0.95 was measured: exact matches score 1.000, and related
  sentences top out at 0.87. A robot saying the right sentence beats a human saying the
  wrong one.
- **Alternatives.** Synthesis everywhere; a lower threshold. The first guess, 0.72,
  served a recording of a different sentence.
- **Revisit.** If the clip library grows enough to re-measure.

## Python 3.13

- **Reason.** The installed interpreter, and the target ruff and pyright check against.
- **Alternatives.** The brief's 3.12.
- **Revisit.** When 3.14 is the default uv installs.

## Key to the codes in older comments

Comments written before these docs cite a design document that was never committed,
by code. Each code names a decision recorded above or in `docs/CODE_STANDARDS.md`:

| Code | Decision |
|---|---|
| D1 | The curriculum is human-authored: the Wortliste is the spine, the story arc is written by hand |
| D2 | The event log is the product; scheduler state is a projection |
| D4 | No model authors German the learner learns from without the syllabus check; models may write English |
| D5 | Generate ahead of time: the exercise bank and the overnight prefetch |
| §3 | Deadline-aware scheduling toward the exam date (off for now) |
| §4 | Deterministic code decides scheduling and grading; models only where judgement is needed |
| §6 | Measure before adding retrieval machinery |
| §7 | The interactive budget (p99 under 200 ms) and the learner's overrides as an eval set |
| §9.1 | The model bake-off: syllabus conformance per model |
| §10 | What not to build: a simulated speaking partner |
