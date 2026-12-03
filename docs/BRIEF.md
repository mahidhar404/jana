# Jana — German Instructor with Evals at the Core

> **Read this whole file before writing any code.** It is the source of truth for what Jana is, how it is built, and in what order. If something here conflicts with a request, stop and ask Mahi.

---

## 1. What we are building

Jana is a personal German tutor, in the spirit of Duolingo but narrower and more honest. It is built for one real learner (Mahi, currently around A1 and targeting the **Goethe B1 exam in late December 2026**). It is also a portfolio project for AI engineering roles in Germany and Europe.

**The differentiator is not the app. It is the evaluation suite.** Plenty of language apps exist. Very few can show, with numbers, how often their AI tutor is right, when it is wrong, and how a change made it better or worse. Jana can.

### Product goals (what the learner gets)
1. **Grammar drills** on the topics that matter for A2–B1: articles and gender, cases (Nominativ/Akkusativ/Dativ), prepositions, verb conjugation, word order.
2. **Error feedback**: the learner writes a sentence, Jana finds the mistakes, corrects them, and explains the rule.
3. **Spaced repetition** for vocabulary and grammar items, so weak areas come back at the right time.
4. **Progress tracking** per skill, so the learner sees what is improving.
5. **Level-appropriate conversation practice** that stays within B1 vocabulary.

### Engineering goals (what the portfolio shows)
1. An **eval-first** workflow: test cases exist before the prompt that is meant to pass them.
2. **Measured reliability**: every case runs several times; variance is reported.
3. **Local vs. API comparison** with real numbers (quality, latency, cost, thermal load).
4. **Agent-operable design**: a CLI and an MCP server, so agents can use Jana.
5. **Agent-maintained codebase**: hooks and skills that stop changes from silently breaking the evals.

### Non-goals (do not build these)
- Accounts, multi-user, payments, mobile apps.
- Speech recognition or text-to-speech (maybe much later).
- Gamification beyond a simple streak and progress view.
- Covering every CEFR level. A1–B1 only.

---

## 2. Core design principle: LLM only where it earns its place

**Use deterministic code wherever possible. Use the LLM only for what code cannot do.**

| Task | Done by | Why |
|---|---|---|
| Scheduling reviews (spaced repetition) | Code (SM-2) | Math, not language. Must be exact and testable. |
| Checking a drill answer that has an answer key | Code | String comparison after normalization. No model needed. |
| Checking vocabulary level | Code (word list + lemmatizer) | Deterministic, cheap, fully testable. |
| Finding and explaining errors in free text | LLM | Needs language understanding. |
| Generating new drill items | LLM, then validated by code | LLM creates; code checks the format and answer key. |
| Conversation practice | LLM, constrained by level checker | Needs fluency; level is enforced by code. |

Every LLM call has a **structured JSON output schema**. Free-text output is never parsed with regex. This is what makes code-graded evals possible.

---

## 3. Architecture

### 3.1 Stack (with reasons — record any change in DECISIONS.md)
- **Python 3.12, uv, ruff, mypy, pytest** — Mahi's existing toolchain.
- **FastAPI** for the web API.
- **SQLite** for storage. One user, one machine; Postgres would add operational cost with no benefit. Revisit only if a real need appears.
- **Typer** for the CLI.
- **Ollama** for the local model (currently `gemma4:12b-mlx` on an M5 Pro with 24GB). Use Ollama's structured output (`format` with a JSON schema).
- **Anthropic API** as the comparison model (pick a current Claude model at build time; keep the model name in config, never hard-coded).
- **spaCy with `de_core_news_sm`** for German lemmatization in the level checker.
- **Frontend**: a small React + Vite app (Mahi has React experience). Built late (Stage 5). Until then, the CLI is the interface.
- **Inspect** (UK AI Security Institute's eval framework): ported to in Stage 7, *after* the custom harness is understood.

### 3.2 Folder layout
```
jana/
  BRIEF.md            # this file
  CLAUDE.md           # how Claude Code works on this repo
  DECISIONS.md        # every design decision, with the reason and alternatives
  LEARNING.md         # Mahi's explain-backs, written from memory after each stage
  pyproject.toml
  Makefile
  src/jana/
    config.py
    models/           # model adapters
      base.py         # ModelClient protocol: generate(prompt, schema) -> dict + usage
      ollama.py
      anthropic.py
    tutor/
      schemas.py      # Pydantic models for every LLM output
      correction.py   # error detection/correction/explanation
      generation.py   # drill item generation + validation
      conversation.py
      prompts/        # one file per prompt, versioned (e.g. correction_v1.md)
    learning/
      srs.py          # SM-2 scheduling (pure functions)
      drills.py       # drill selection and answer checking
      progress.py     # per-skill mastery
    level/
      wordlist.py     # load Goethe B1 word list
      checker.py      # % of lemmas outside the allowed level
    storage/
      db.py           # SQLite access
      schema.sql
    cli.py
    mcp_server.py
    api/
      main.py
  evals/
    SCHEMA.md         # copy of section 5 of this brief
    cases/            # JSONL test cases (hand-written by Mahi)
    harness/
      runner.py       # runs cases against a model, k times each
      scorers.py      # scoring functions (hand-written by Mahi)
      report.py       # summary table + per-failure listing
    baselines/        # committed reference scores per model
    runs/             # raw run outputs (gitignored)
  data/
    wordlists/        # Goethe B1 list (gitignored; see 3.4)
  web/                # React frontend (Stage 5)
  tests/              # unit tests for deterministic code
```

### 3.3 Model adapter contract
Every model sits behind one interface so the eval harness can swap them:

```python
class ModelClient(Protocol):
    name: str
    def generate(self, prompt: str, schema: type[BaseModel]) -> GenerationResult: ...

@dataclass
class GenerationResult:
    output: dict          # parsed, schema-valid JSON
    raw_text: str
    latency_ms: int
    input_tokens: int
    output_tokens: int
    error: str | None     # set if the output failed schema validation
```

A schema-validation failure is **recorded, not hidden**. It counts as a failure in the evals.

### 3.4 Data and licensing
- The Goethe-Institut publishes a B1 word list (Wortliste) as a PDF on its website. Mahi downloads it manually into `data/wordlists/`. Write a parser for it. **Do not commit the PDF or the parsed list**; keep the folder gitignored and record the source and download date in DECISIONS.md.
- Learner corpora (for example MERLIN, which contains rated German learner texts) can be used later for more realistic test cases. Check each corpus's license before using it, and record the source of every case.

### 3.5 The correction output schema
This is the most important schema in the project, because most evals grade it.

```python
class GrammarError(BaseModel):
    span: str                 # exact substring of the input that is wrong
    correction: str           # what it should be
    rule_id: str              # from the rule taxonomy (section 4)
    explanation: str          # short, in English, at learner level

class CorrectionResult(BaseModel):
    has_error: bool
    errors: list[GrammarError]
    corrected_sentence: str   # the full corrected sentence (or the input, if correct)
```

---

## 4. Rule taxonomy (Mahi owns this list)

Each error is tagged with a `rule_id`. This lets evals report accuracy **per grammar topic**, not just overall. Starting set:

| rule_id | Meaning | Example error → fix |
|---|---|---|
| `ART_GENDER` | Wrong gender of definite article | das Tisch → der Tisch |
| `ART_ACC_MASC` | Masculine article not changed to accusative | ein Hund → einen Hund (after *haben*) |
| `PREP_DAT_FIXED` | Dative-only preposition: aus, bei, mit, nach, seit, von, zu | mit der Bus → mit dem Bus |
| `PREP_ACC_FIXED` | Accusative-only preposition: durch, für, gegen, ohne, um | für dir → für dich |
| `PREP_TWOWAY_DIR` | Two-way preposition with movement (wohin?) → accusative | in der Park (going) → in den Park |
| `PREP_TWOWAY_LOC` | Two-way preposition with location (wo?) → dative | auf den Tisch (lying) → auf dem Tisch |
| `PREP_CONTRACTION` | Missing contraction where it is standard (zur, zum, im, am, ins). Often style rather than a hard error, so cases must list both forms as acceptable | zu der Schule → zur Schule |
| `NONE` | No error (used for correct sentences) | — |

New topics (verb position, conjugation, adjective endings) are added here **before** cases for them are written.

---

## 5. Eval case format

Each line in an `evals/cases/*.jsonl` file is one case:

```json
{
  "id": "prep-001",
  "task": "correction",
  "rule_id": "PREP_DAT_FIXED",
  "cefr": "A1",
  "input": "Ich fahre mit der Bus.",
  "has_error": true,
  "expected_corrected": ["Ich fahre mit dem Bus."],
  "expected_span": "der",
  "key_points": ["'mit' always takes the dative", "'Bus' is masculine, so dative is 'dem'"],
  "source": "drafted by Claude; verify against course book",
  "verified": false,
  "notes": ""
}
```

Field rules:
- `expected_corrected` is a **list**: some errors have more than one acceptable fix.
- `key_points` are the facts a correct explanation must contain. Used by the LLM judge in Stage 6.
- `verified` is `false` until Mahi has checked the case against a trusted source (course book, grammar reference, or a fluent speaker). **Unverified cases are reported separately and never used as a regression gate.**
- Include correct sentences (`has_error: false`). Without them, a tutor that flags everything as wrong would look perfect on recall.

---

## 6. Metrics

All metrics are computed per run, per model, per prompt version, and broken down by `rule_id`.

| Metric | Definition | Grader |
|---|---|---|
| Detection precision | Of sentences the tutor flagged, how many really had an error | Code |
| Detection recall | Of sentences with an error, how many the tutor flagged | Code |
| Correction accuracy | `corrected_sentence` matches any `expected_corrected` after normalization (whitespace, final punctuation) | Code |
| Rule accuracy | Tutor's `rule_id` matches the case's `rule_id` | Code |
| Schema validity | % of outputs that parsed into the schema | Code |
| Explanation correctness | Explanation contains all `key_points` and states no false rule | LLM judge (Stage 6), validated against Mahi's labels |
| Level compliance | % of lemmas in tutor output that are on the B1 list | Code |
| Reliability | Each case runs k=5 times. Report mean pass rate **and** pass^k (all 5 passed) | Code |
| Latency / tokens / cost | Per call, averaged | Code |

**Every run records**: model name, prompt file and its hash, git commit, timestamp, k, and case file hashes. A number without this metadata is not a result.

The report always ends with a **failure listing**: each failed case with input, expected output, and actual output. Reading failures by hand comes before any change to prompts.

---

## 7. Build stages

Stages are in order. Do not start a stage until the previous one is done **and** Mahi has written its explain-back in LEARNING.md.

### Stage 0 — Repo foundation (week 1)
- uv project, ruff, mypy, pytest, Makefile (`make test`, `make lint`, `make eval`), `.gitignore`.
- Empty DECISIONS.md and LEARNING.md with templates.
- **Done when**: `make test` and `make lint` pass on an empty project.

### Stage 1 — Eval harness and first prompt (weeks 1–2)
- Model adapters for Ollama and Anthropic, behind `ModelClient`.
- `CorrectionResult` schema and `correction_v1` prompt.
- Harness: load cases, run each k times, score, write raw results to `evals/runs/`, print summary and failure listing.
- **Mahi writes** `evals/cases/grammar_core.jsonl` (starting from the 10 drafted cases, growing to 50) and the scoring functions in `scorers.py`. Claude Code builds the runner and report around them and reviews Mahi's code.
- **Done when**: `make eval MODEL=ollama` produces a report for 50 cases, and the first baseline is committed.

### Stage 2 — Level checker (weeks 2–3)
- Parse the Goethe B1 word list; lemmatize text with spaCy; report % on-list and the off-list words.
- Unit tests for tricky cases: separable verbs, compound nouns, inflected forms.
- **Done when**: the checker runs on any tutor output and is part of the eval report.

### Stage 3 — Learner features (weeks 3–6)
- SQLite schema: items, reviews, attempts, skills.
- SM-2 scheduling as pure functions with full unit tests. (SM-2 is chosen over FSRS because it is simple enough to understand completely. FSRS can come later.)
- Drill engine: pick due items, check answers against keys, record attempts, update mastery per `rule_id`.
- Drill generation by LLM, **validated by code** before use (schema valid, exactly one accepted answer, level check passes).
- **Done when**: Mahi can do a daily 20-minute session from the CLI and see progress.

### Stage 4 — CLI and MCP server (weeks 6–7)
- CLI: `jana drill`, `jana check "<sentence>"`, `jana progress`, `jana eval run --model ...`.
- MCP server exposing: `check_sentence`, `get_due_drills`, `submit_answer`, `get_progress`.
- **Done when**: Claude (desktop app) can quiz Mahi through the MCP server.

### Stage 5 — Web UI (weeks 7–9)
- FastAPI endpoints mirroring the CLI; React frontend with drill, check, and progress screens.
- **Done when**: the daily session works in the browser.

### Stage 6 — LLM judge and judge validation (weeks 9–11)
- Judge prompt that grades explanations against `key_points` and flags false rules.
- Mahi hand-labels 100 explanations (correct / incorrect / partially). Measure judge agreement with Mahi; test for position, length, and self-preference bias.
- **The judge is only used as a metric once agreement is measured and reported.**
- **Done when**: explanation correctness appears in reports with the judge's measured agreement next to it.

### Stage 7 — Local vs. API report and Inspect port (weeks 11–13)
- Full comparison: quality per `rule_id`, reliability, latency, cost, and Mac thermal notes during runs.
- Port the suite to Inspect so anyone can run it.
- **Done when**: a written comparison report exists in the repo.

### Stage 8 — Agent-maintained codebase (weeks 13+)
- Claude Code **skills** for recurring tasks: add a rule to the taxonomy, add eval cases, add a drill topic.
- **Hooks**: run the fast eval subset before every commit; block edits to `evals/cases/` and `evals/harness/scorers.py` unless Mahi explicitly approves.
- Regression gate: a change fails if verified-case scores drop below the committed baseline by more than a set threshold.
- **Done when**: a prompt change that hurts accuracy is caught automatically.

### Throughout
- Write one public post per finished stage (what was built, what the numbers showed, what failed).
- Mahi's own learning outcome is tracked too: drill accuracy over time per skill, and the B1 exam result.

---

## 8. How Mahi learns from this project (non-negotiable)

The main goal is that **Mahi understands every part of the system** and can defend it in an interview at implementation depth.

1. **Plan before code.** For each stage, Claude Code first explains the plan in plain words: what files, what each does, why this design, what alternatives were rejected. Mahi approves before any code is written.
2. **Small steps.** One small, reviewable change at a time. No file over ~300 lines. No new dependency without a one-line reason in DECISIONS.md.
3. **Mahi writes the judgment parts.** Test cases, scoring functions, and the rule taxonomy are written by Mahi. Claude Code reviews them and points out gaps, but does not write them unless asked.
4. **Explain-back.** After each stage, Mahi writes in LEARNING.md, from memory, how the stage works. Claude Code then asks him three questions about it and points out anything he got wrong.
5. **Break it on purpose.** At the end of each stage, Claude Code proposes one deliberate bug. Mahi predicts what will fail and how, then they run it and compare.
6. **Decisions are written down.** Every non-obvious choice goes into DECISIONS.md with: the decision, the reason, the alternatives, and what would make us revisit it.
