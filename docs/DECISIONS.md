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

## Embeddings in SQLite, searched by exact cosine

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
