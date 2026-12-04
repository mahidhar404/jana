# Plan: Jana rebuilt from the four course repos

> **Status: approved by Mahi on 4 December 2026, with the decisions in 4.2.** The
> checklist that tracks the build is `docs/PLAN.md`; this file is the reasoning behind it.
>
> Part 1 is Jana today, read from the code on 3 December 2026 (commit `4f8bb39`). Part 2
> is what the four course repos teach, file by file, with the full ledgers in
> `docs/review/`. Part 3 is the review of `docs/review/PLAN_PRODUCTION_ARCHITECTURE.md`
> (`docs/PLAN_PRODUCTION_ARCHITECTURE.md` points at it). Part 4 is the plan.

---

## Part 1. Jana today

### 1.1 Shape

```
web/ (React 19, Vite, three.js)        backend/session.py (terminal)
        │  /api/*  (47 routes)                │
        ▼                                     ▼
backend/web.py (FastAPI, one Db dependency per request)
        │
        ├── PURE, no network:  core · fsrs · scheduler · grader · lexicon
        ├── learner features:  story · tutor · grammar · modules · teile · journey
        │                      explain · bank · prefetch · audio · wordlookup
        ├── generation.py ─► agent_service.py ─► agent/   (the only way to a model)
        ├── events.py (append-only) ─► project.py (rebuilds item_state, grammar_state,
        │                                           confusion_edge)
        ├── memory.py ─► agent/embeddings.py   (vectors in SQLite, exact cosine)
        └── ingest/ (Wortliste PDFs, glossaries, grammar lessons, whisper-aligned clips)

agent/   models · schemas · structured · tasks · instructions/*.md · embeddings · stub
context/ grammar_rules.toml (Mahi's taxonomy)
evals/   cases/*.jsonl · runner · scoring · report · gate · baselines · bakeoff
```

Size: about 10,400 lines of Python in 52 modules, 265 tests at 84.4% coverage, one web
app in ten feature folders (`codex`, `day`, `episode`, `exam`, `grammar`, `journey`,
`me`, `shell`, `vocab`, `activities`).

### 1.2 The database (SQLite, `data/jana.db`)

| Kind | Table | Columns | Written by |
|---|---|---|---|
| **Truth** | `event` | `id, ts, kind, payload_json`; triggers forbid UPDATE and DELETE | `events.append` only |
| **Derived** | `item_state` | `item_id, modality, stability, difficulty, due_at, rung, reps, lapses, last_seen_at` | `project.py` only |
| | `grammar_state` | `point_id, stability, difficulty, due_at, reps, lapses, last_seen_at` | `project.py` only |
| | `confusion_edge` | `item_a, item_b, weight, last_observed_at` | `project.py` only |
| **Content** | `item` | `id, lemma, pos, gender, plural, sense_gloss_en, cefr_level, wortliste_ref, principal_parts, item_type, source, gloss_source` | ingest |
| | `syllabus_token` | `token, cefr_level, source` | ingest |
| | `grammar_point` | `id, name, cefr_level, description_en, prerequisite_ids` | ingest |
| | `sentence` | `id, de, en, source, cefr_hint, lesson_ord` | ingest |
| | `clip` | `id, source, start_s, end_s, text, path, created_at` | ingest |
| | `exercise` | `id, item_ids, exam_module, task_type, prompt, reference_answer, distractors_json, source, generated_by, validated` | `bank.save` |
| | `embedding` | `id, kind, ref_id, text, model, dim, vector (float32 BLOB), created_at`; unique on `(kind, ref_id, model)` | `memory.remember` only |
| **Story** | `story_day` | `id, day_number, date, title, setting_de, setting_en, npc_name, npc_role, theme, target_ids, status, created_at` | `story.py` |
| | `story_turn` | `id, day_id, ord, speaker, de, en, learner_input, input_lang, correction, provenance, validated, created_at` | `story.py` |
| | `story_vocab` | `day_id, item_id, first_seen` | `story.py` |
| **Other** | `session`, `mock_exam` | session plans; mock results | `core.py`, exam routes |

Event kinds: `session_started`, `session_ended`, `item_introduced`, `exposure`, `attempt`
(with `response, correct, grade, latency_ms`), `grader_override`.

Live counts at session start: 100 events, 2,988 items, 49 banked exercises, 4,938 clips,
7,905 embeddings.

### 1.3 The model layer (`agent/`)

| Piece | Today |
|---|---|
| Providers | Ollama `gemma4:12b-mlx` (reasoning off), DeepSeek `deepseek-chat`, OpenRouter `openrouter/auto` through the OpenAI SDK; Claude `claude-opus-5-5` through the Anthropic SDK |
| Routing | `authoring_client()`: every configured remote in the order Anthropic, OpenRouter, DeepSeek, then Ollama, through `Fallback`. `local_client()`: Ollama. Every task today uses `authoring()` |
| Output schemas | `NpcLine`, `LearnerLine`, `GrammarError`, `CorrectionResult`, `GrammarPoint`, `GrammarExplanation`, `SentenceExplanation`, `TutorTurn`, `WritingCorrection`, `SchreibenGrade`, `SprechenGrade`, `JsonObject` |
| Calls | `ask` (one schema-checked answer) and `ask_german` (German that must pass `lexicon.check`, retried up to `MAX_RETRIES = 2` with the failing words fed back) |
| Instructions | 8 files in `agent/instructions/`: `correction`, `explain_sentence`, `grammar`, `npc`, `render`, `schreiben`, `sprechen`, `tutor`. Inline prompts remain in `modules.py`, `teile.py`, `grammar.py` |
| Embeddings | `nomic-embed-text` on Ollama, unit vectors, `None` only when the server is unreachable |
| Tests | `stub.py` stands in for every model; `conftest.py` sets `JANA_DB` to a temporary file |

### 1.4 Evals

- One task measured: **correction**. 10 drafted cases in `evals/cases/grammar_core.jsonl`
  (`verified: false`), 9 rule families in `context/grammar_rules.toml`.
- Scoring in `evals/scoring.py`: detection, exact correction, span, false positives,
  schema validity, latency; per rule.
- Baseline `evals/baselines/ollama-gemma4-12b-mlx.json`: 45 of 50 at k=5, schema
  validity 100%. `gate.py` fails a run that drops below it.
- `bakeoff.py` measures how often a model's German stays in the syllabus.
- Not measured: explanations, tutor turns, story lines, grading of Schreiben and
  Sprechen, drill generation, retrieval.

### 1.5 Stack

| Layer | Choice |
|---|---|
| Python | 3.13, uv; FastAPI, Pydantic, numpy, openai, anthropic, uvicorn |
| Checks | ruff (UnderCover's rule set), pyright, pytest + pytest-cov at 80%, all via `npm run check`; lefthook before every commit |
| Web | Vite 6, React 19, TypeScript 7 strict, three.js via react-three-fiber, motion, zustand |
| Store | SQLite with WAL; embeddings in the same file |
| Models | Ollama on an M5 Pro with 24 GB; DeepSeek, OpenRouter and Claude when keys are set |
| Speech | the browser's own speech recognition and synthesis; real recordings aligned with whisper.cpp at ingest |
| Hosting | none: `npm run dev` on `127.0.0.1:8420` |

### 1.6 Recorded decisions that any plan must respect or overturn openly

From `docs/DECISIONS.md`: the event log is the product; FSRS rather than SM-2; **no
agent framework**; OpenAI SDK for compatible providers and Anthropic SDK for Claude;
reasoning off for the correction task; taxonomy in TOML; pytest and argparse; pyright;
flat packages; **embeddings in SQLite by exact cosine, revisit past about 100k vectors or
a second writer**; real recordings before synthesis; Python 3.13.

From `docs/BRIEF.md`: stages in order, each closed by Mahi's explain-back; Stage 1 is
open; **non-goals are accounts, multi-user, payments and mobile apps**; SQLite because
there is one user on one machine.

From `intent/intent.md`: retention wins; no streaks or loss-aversion; never show
unvalidated German; latency is a pedagogy bug; the story is the centre.

---

## Part 2. What the course repos teach

### 2.1 Coverage

Every course file was given a verdict (ADOPT, ADAPT, HAVE, REJECT, INFO) in a ledger in
`docs/review/`. `community_contributions/` was left out on Mahi's instruction of 4 December.

| Repo | Files | Read in full | Skimmed or partial | Skipped | Ledger |
|---|---|---|---|---|---|
| `production/` | 39 | 36 | 1 (`uv.lock`) | 2 images | `ledger-production.md` |
| `agents/` weeks 1–3, guides, setup | 186 | 117 + 24 identical copies | 21 (generated reports, CSS) | 24 (lockfiles, empty files, a PDF) | `ledger-agents-1-3.md` |
| `agents/` weeks 4–6 | 107 | 101 | 3 | 3 (logo, lockfiles) | `ledger-agents-4-6.md` |
| `llm_engineering/` weeks 1–4, guides, setup, extras | 56 | 49 | 5 | 2 | `ledger-llm-1-4.md` |
| `llm_engineering/` weeks 5–8 | 145 | 66 | 6 | 73 (72 sample company documents in `week5/knowledge-base`, which are test data, and a `.gitkeep`) | `ledger-llm-5-8.md` |
| `undercover/` labs and guides | 80 | 60, plus 11 free-tier notebooks read as diffs | 6 (repeated AWS setup code) | 3 | `ledger-undercover-labs.md` |
| `undercover/` final build (`origin/week3day5-end`): docs, root, core modules | 408 | 36 | 29 | 13 | `ledger-undercover-product.md` |
| … the same build: tests, copilot, data, runtime, PLAN docs | (of the 408) | 136 | 16 (tests read by their names) | | `ledger-undercover-gaps-python.md` (per-file table only; its summary was written here) |
| … the same build: dashboard and e2e | (of the 408) | 127 | 1 (`styles.css`) | | `ledger-undercover-gaps-web.md` |

Not in the repos, so not checkable: `llm_engineering` week 3 (HuggingFace, quantisation,
Whisper) and week 7's training code live in Colab links; `production/`'s `alex` project is
a separate repo.

Found in passing, not touched: five `llm_engineering` notebooks and four `agents/` files
(`README.md`, `pyproject.toml` and `uv.lock` deleted; `1_lab1.ipynb` changed) carry Mahi's own
uncommitted edits. Reviewers read the committed versions.

### 2.2 What each repo is for, in one line

- **`llm_engineering/`**: the model layer. One SDK for many providers, structured output,
  prompt caching, cost per call, RAG and how to measure it, baselines before models, and
  the evidence on fine-tuning.
- **`agents/`**: when an agent is worth it, which is rarely. Code orchestration over
  handoffs, explicit checks over framework guardrails, bounded loops, MCP servers, tracing.
- **`undercover/`**: the engineering method Jana copies. Checks from day one, a brief then
  a plan then a build, evals with a held-out set and a keep-or-roll-back rule, least
  privilege enforced in code, tests that assert invariants, and e2e against stand-ins.
- **`production/`**: deployment. One container on Lambda, cost guards before resources,
  CI/CD with OIDC, and what "public" costs.

### 2.3 The learnings that shape the plan

Ranked by value to Jana. Each names its source; the ledgers have the detail.

| # | Learning | Source | Jana today |
|---|---|---|---|
| L1 | **Code decides, the model writes words.** Business rules, numbers the user sees and grades are computed in code; a model only phrases them. Moving a calculation from the prompt to code cut wrong answers from 36 to 8 of 75. | `undercover` w2d1 payout, COPILOT criteria; `agents` `2_lab2`, `research_manager.py` | HAVE for grading and German (`grader.py`, `lexicon.check`); make it a written standard |
| L2 | **Record every model call** with its trace, latency, tokens, cost and retries, kept locally. Profile before optimising. | `undercover` `record_call`, `test_costs.py`; `production` week2/day3; `agents` `tracers.py` (idea only) | `Generation` holds latency and tokens, then they are thrown away outside evals |
| L3 | **Evals with a held-out set, measured noise and a keep-or-roll-back rule.** A change is kept only if it beats run-to-run noise on held-out cases and worsens nothing past a tolerance. | `undercover` `verdict.py`, w2d5, IMPROVE | `gate.py` checks only a drop of 0.05, which is inside the noise: the 45 of 50 are 10 cases run five times, the five runs of a case fail together (prep-002 failed all five), so the honest unit is the case, and 9 of 10 has a 95% Wilson interval of 60–98% |
| L4 | **Baselines before models; show uncertainty.** "Flag nothing" and "echo the input" rows; confidence intervals on every number. | `llm_engineering` week6 `Tester`, `results.ipynb` | none |
| L5 | **Production failures become eval candidates**, triggered by code. | `agents` twin `record_unknown_question` (as inspiration); `undercover` harder sets | `grader_override` events exist; nothing reads them |
| L6 | **A judge is calibrated before it is trusted**; an undecided judge never counts as a pass. No course repo calibrates its judge; Jana's brief already requires it. | `llm_engineering` `AnswerEval` (rubric shape), `agents` `qa_agent` (anti-example), `undercover` `judge.py` | Stage 6, not started |
| L7 | **Least privilege by construction.** A caller's power is the closed list of functions in its module; tool schemas carry no ids the model could change; refusals checked before any model call. | `undercover` `agent/api.py`, `tools.py`, `test_tools.py`, `gates.py`, `test_api_key.py` | no MCP or CLI surface yet |
| L8 | **The MCP server is a thin, closed adapter** over existing functions, over stdio; resources for context code reads, tools for actions. | `agents` `6_mcp/accounts_server.py`; `undercover` `context/server.py` | Stage 4, not started |
| L9 | **Typed contracts end to end.** Pydantic response models, `operation_id`s and one-line descriptions, tested against the OpenAPI document; MCP tools derived from the same list. | `undercover` `api_rules.py`, `test_openapi.py`, `agent_api.py` | routes return `dict[str, Any]`; `public()` strips answers by hand |
| L10 | **The web app gets the same check depth as Python**: ESLint, vitest at 80%, Playwright e2e on the real backend with a model stand-in at its network contract. | `undercover` dashboard, `e2e/`, `eslint.config.js` | tsc and build only |
| L11 | **Never lose the learner's work**; one vocabulary for loading, empty, failed and retry. | `undercover` `useLoad`, `useAction`, `StateMessage`, MessageBox | three bugs, below |
| L12 | **Measure retrieval before buying retrieval machinery.** Score retrieval apart from the answer (MRR, recall@k); compare with plain lookup first. No course product needs a vector database at Jana's size; UnderCover ships none. | `llm_engineering` week5 `eval.py`; `undercover` w2d2 `found_fact` | exact cosine over SQLite; no retrieval eval |
| L13 | **No fine-tuning at this size.** Retrieving five labelled neighbours beat a fine-tune; a frontier fine-tune on little data got worse than its base. | `llm_engineering` week6–8 `results.ipynb` | none planned |
| L14 | **Prompt caching: static prefix first; stream only what is already validated.** | `llm_engineering` week2/day1, week1/day5 | correction prompt already static-first; no streaming |
| L15 | **The model is versioned configuration**, changed through an eval, never a free UI toggle. | `undercover` `configuration.py`, `SettingsPage` | provider order in code; no record per run of what answered |
| L16 | **Cost guards before resources**: budgets, a concurrency cap, a kill switch, a spend cap on the paid model; deploy by hand after checks pass. | `production` week1/day5, week2/day4–5 | nothing deployed |
| L17 | **Decide where state lives before choosing compute.** | `production` week2/day2 `USE_S3` | SQLite on the Mac |
| L18 | **Tests that assert invariants**: crash between write and projection and recover; dump every response and find no answer; importing the app opens no socket; a canary for each provider quirk. | `undercover` `failures.py`, `test_restart.py`, `test_evaluations.py`, `test_entrypoint.py`, `test_dispatcher.py` | rebuild test and boundary tests exist |

**What all four repos agree on, against the hype:** stay with single structured calls until
an eval forces otherwise; orchestrate in code; no agent framework for one-call tasks
(`agents` `2_lab2`, `4_lab4`, `sidekick.py`; `undercover` week2day4 deleted its queue agent for
a code dispatcher). Jana's decision "No agent framework" stands, with the course's own evidence.

### 2.4 Bugs the review found in Jana

Confirmed in the code on 4 December:

1. `web/src/features/episode/Episode.tsx:59` clears the learner's typed German **before**
   `api.speak` returns, so a failed call deletes the retrieval attempt itself.
2. `web/src/features/vocab/Flashcards.tsx:44` swallows a failed `api.grade`, so an FSRS review
   can be lost while the card moves on: spacing breaks and "due" becomes dishonest.
3. 14 silent `.catch` handlers in the web app (outside `api.ts`); in `Shell.tsx`, `Me.tsx` and
   `exam/shared.tsx` a failed load leaves the screen loading forever.
4. `backend/memory.py` `_matrix` reads every vector from SQLite on every search. Fine at 8k
   rows; at 40k it reads over 100 MB per query (not yet timed).
5. `agent/models.py` never sets Ollama's `num_ctx`, so long tutor histories may be cut
   silently at Ollama's default context window (not yet measured).

---

## Part 3. Review of `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

### 3.1 Its citations

| Claim | Verdict |
|---|---|
| One OpenAI client for Ollama and DeepSeek (`agents/guides/09`, `2_lab2`) | Confirmed |
| `reasoning_effort="none"` comes from `guides/09` | **Wrong.** The guide never mentions it. Jana's setting comes from its own measurement in `docs/DECISIONS.md` |
| "3–5× latency spikes and tool-call loops on 12B local models" (`guides/09`) | **Wrong.** No such figure anywhere |
| `sidekick.py`: bounded evaluator loop, `MAX_RETRIES = 2`, deterministic fallback | **Wrong in detail.** It uses `MAX_ATTEMPTS = 3`, an LLM evaluator and no fallback. Jana's `ask_german` already is the stronger version |
| `tracers.py` `LogTracer` logs model spans with latency and tokens | **Partly wrong.** Text lines only; no latency, tokens or cost |
| `mcp_servers.py` is the MCP server | **Wrong.** It is client launch configuration; the server pattern is `accounts_server.py` (confirmed) |
| `record_unknown_question` writes unverified eval candidates | **Adaptation, not the source.** It sends a phone notification |
| `week5/pro_implementation` `PersistentClient`, `Chunk`, `rewrite_query`, `merge_chunks`, `rerank`, `fetch_context` | Names confirmed. "Dual retrieval" is one collection queried twice; the rerank is an LLM call keeping 10, not a sort keeping 5; the metadata schema is the plan's own |
| `week5/evaluation/eval.py` `RetrievalEval` with MRR, nDCG, keyword coverage | Partly: the metrics are module functions; it evaluates the basic pipeline, not the pro one; nDCG defaults to k=10 |
| Lambda Web Adapter + Function URL, App Runner closed to new customers, ECS Express ~$16/month idle, OIDC | Confirmed (`production/week1/day5`, `week2/day5`) |
| `finale/README.md` as a source for this architecture | **Wrong.** It covers Bedrock AgentCore |
| Terraform with ECR, container Lambda, Function URL, budgets | **Not in the course.** Its Terraform is zip Lambda + API Gateway + S3 + CloudFront; budgets are made by hand |
| `DATABASE_URL` switch, `NullPool`, `prepare_threshold=None`, `compare_digest`, `check:server`, stateless MCP with a server per request, port 6543 | Confirmed, but the switch comes from `undercover` DURABLE (w2d3) and depends on SQLAlchemy Core, which Jana does not use |
| pgvector in `undercover` | **Wrong.** No vector store anywhere in UnderCover's product; pgvector appears only as an optional exercise |
| `X-API-Key` protects Jana's web routes | **Misapplied.** UnderCover's key identifies a machine; in a React bundle it is public and protects nothing. The plan's version also fails open when the key is unset; the course fails closed |
| Prompt-injection screen on public inputs before paid calls | **Misapplied.** The course screens customer-written text before an agent whose tools move money. Jana has neither; the screen would add a model call to every input |
| Phase 6 combines Lambda Web Adapter with the Mangum per-request trap | **Inconsistent.** The trap exists only under Mangum (a zip deploy); the adapter route avoids it |
| Aurora Serverless v2 in `production/` (`alex`) | Unverifiable here |
| `nomic-embed-text` is English-only; `bge-m3` is multilingual | Plausible, not verified by any course file. To be settled by a retrieval eval, not by assertion |

### 3.2 Its six phases

| Phase | Verdict | Why |
|---|---|---|
| 1. Local/DeepSeek switch, topbar toggle, bake-off | **Keep the bake-off and the DeepSeek baseline; drop the learner-facing toggle; keep Claude.** | The adapter already exists (HAVE). A one-click switch bypasses the eval gate (L15) and contradicts "the app decides". Removing `anthropic` reverses a recorded decision and the brief's Stage 7 comparison model for no gain. Mahi decides (D5) |
| 2. ChromaDB + bge-m3 + pgvector seam | **Reject the store; test the encoder.** | Three stores to keep equal, against a recorded decision whose revisit trigger (100k vectors or a second writer) has not fired, and no course product needs one at this size (L12). Fix `_matrix` first; let a retrieval eval choose between `nomic-embed-text` and `bge-m3`; the `embedding.model` column already makes a re-index safe |
| 3. Live Q&A store indexing everything | **Reject as designed; keep the idea of a structured memory of mistakes.** | The course stores structured facts written by code, never raw free text (`undercover` `agent/memory.py`, CONTEXT step 4). Jana's `event` log already is that memory. An LLM summary per event is unvalidated text and a model call in the learner's wait |
| 4. Agentic RAG + evaluator + telemetry + RAG evals | **Split it.** Telemetry: build first (L2). Evaluator: already HAVE. RAG evals: build before any RAG (L12). "Agentic" RAG with rewrite and rerank: only if a retrieval eval shows a miss that a deterministic rule-card lookup cannot fix. | Each rewrite or rerank is a model call before the answer: a latency cost the intent calls a pedagogy bug |
| 5. MCP server | **Keep, in the course's shape and the brief's scope.** | Stdio, four tools and two resources, closed list (L7, L8). Drop `set_model_mode` (an outside agent changing configuration), `ask_jana` and `search_past_questions` until each has a reason |
| 6. AWS | **Defer behind decisions D1–D3; reshape if built.** | The brief excludes multi-user; Lambda cannot reach Ollama; a 10–30 s cold start breaks the first drill; a public bucket would publish clips cut from purchased video. If built: one container, Function URL, cost guards, manual deploy after checks and the gate, clips private, a committed baseline for the cloud model |

---

## Part 4. The plan

### 4.1 The foundation, in eight rules

These are what "a base you can build anything on" means here. Every phase below serves one
or more of them; any future feature is judged against them.

1. **The event log is the truth.** Everything the learner does is an append-only event;
   everything else is derived or content. (HAVE; keep.)
2. **Code decides; the model writes words.** Grades, numbers, schedules and what is shown
   are computed in code. A model's German passes `lexicon.check` before anyone sees it. (L1)
3. **Every model call is recorded and every model change is measured.** No call without a
   record; no prompt, schema or model change without an eval run against the baseline. (L2, L3, L15)
4. **Contracts are typed and tested.** One Pydantic model per response; the OpenAPI document,
   the web client and the MCP tools come from the same list. (L9)
5. **Least privilege by construction.** Each surface (browser, CLI, MCP) is a closed list of
   functions; answers never leave the server before submission. (L7)
6. **No store, service or framework without a measured need.** SQLite, exact cosine and one
   process until a recorded revisit trigger fires. (L12, decisions on record)
7. **Fail closed, and never lose the learner's work.** A failed call leaves the learner's
   input in place and says so; a partial eval run fails the gate. (L11, L18)
8. **The same checks on every layer.** Python and the web app both have lint, types, unit
   tests at 80% and e2e, run before every commit. (L10)

### 4.2 Decisions (Mahi, 4 December 2026)

| # | Decision | Mahi's answer | Status |
|---|---|---|---|
| D1 | Single learner or public product? | **Public product in intent, built for a single learner.** No accounts or sign-in; the design must not block a second learner later. | Decided |
| D2 | Does every event carry a learner id? | Follows from D1: **yes**, one column defaulting to the one learner, so a public product needs no backfill of the append-only log. | Default, Mahi may overrule |
| D3 | Deploy? | **No. Local product building only.** Phase 14 is out of scope until Mahi reopens it. | Decided |
| D4 | Stage order | **Start from the base foundation and tick each checkbox in order**, evolving daily from the evals. | Decided |
| D5 | Providers | Keep all four (Ollama, DeepSeek, OpenRouter, Claude). | Default, Mahi may overrule |
| D6 | Held-out split, case fields, mistake weights, gate thresholds | Drafted as proposals marked as drafts; Mahi decides each. | Default |
| D7 | Exam date, `OTHER` rule, `prep-002`, settings allowlist | Still open in `docs/STATUS.md`. | Open |
| D8 | Out-of-date brief lines | Update `docs/BRIEF.md` to match the recorded decisions, in one reviewed change. | Default, Mahi may overrule |
| D9 | **The 60 days** (new) | **Pre-planned and saved:** every day's scene, plot beat, words, grammar point, exam Teil and words brought back, as one connected workflow; everything the learner does is saved. | Decided; Phase 5 |

### 4.3 The target shape

Small changes to the existing shape, no new stores:

```
web/ ── ESLint · vitest · Playwright (model stand-in)      CLI (jana …)   MCP (stdio)
   │  typed client from response models                        │              │
   ▼                                                           ▼              ▼
backend/web.py ── response models · operation_ids · access inventory ── backend/surfaces.py
   │                                                     (the closed lists for CLI and MCP)
   ├── PURE: core · fsrs · scheduler · grader · lexicon                         (unchanged)
   ├── events.py ─► project.py                                                  (unchanged)
   ├── agent_service.py ─► telemetry.py  (NEW: model_call, append-only, its own table)
   ├── memory.py  (cached matrix; encoder chosen by a retrieval eval)
   └── …
agent/   models (num_ctx, price table) · structured · tasks · instructions/*.md (all prompts)
evals/   cases (split, tempts) · runner (cap, spend estimate) · scoring · report (CIs,
         baselines, misses) · gate (noise, held-out, fail closed) · candidates/ · redteam/
         · retrieval.py (later) · judge.py (Stage 6)
```

`model_call` gets its own append-only table rather than event kinds. Telemetry in the
learner's log would grow every replay and mix operations data into learning history. Same
trigger, same projection rules. This is for the architecture reviewer to confirm.

### 4.4 Phases

Each phase lists what it builds, the retention mechanism or the brief stage it serves, its
day-60 answer, the source, what it rejects, and when it is done. Each lands as its own
commits, with `npm run check` and a fresh-subagent review (only with Mahi's go for the
subagent, per his instruction of 4 December).

#### Phase 1. Stop losing the learner's work (bug fixes)

- **Builds:** clear the story draft only on success; a failed flashcard grade stays on
  screen with a retry and is never dropped; `useLoad`, `useAction` and `StateMessage` replace
  the 14 silent catches, with "what to do next" copy in `copy.ts`.
- **Serves:** spacing (no lost reviews), retrieval (the typed attempt survives); "absence of
  friction". Day 60: a learner who loses a sentence once stops trusting the app.
- **Source:** L11.
- **Done when:** a test for each bug fails before the fix and passes after; no `.catch(() => {})`
  remains outside `api.ts`.

#### Phase 2. Record every model call (telemetry)

- **Builds:** `backend/telemetry.py` and a `model_call` table: trace id per learner action,
  task, provider, model, instruction hash, taxonomy hash, latency, time to first token where
  available, input, cached and output tokens, cost from a dated price table in `agent/models.py`,
  attempts, words rejected by `lexicon.check`, outcome. `agent_service` writes one row per
  `Generation`, including failures. A read-only `/api/telemetry` with p50/p95 per task, and a
  line in `docs/STATUS.md`. Set Ollama's `num_ctx` explicitly and record it.
- **Serves:** Stage 7 (latency and cost from real use); latency is a pedagogy bug, so measure it.
  Q4 and Q7: traces before optimisation.
- **Source:** L2, L14; `undercover` `test_costs.py`.
- **Rejects:** hosted tracing (OpenAI, LangSmith, Langfuse): the learner's German stays on the machine.
- **Done when:** every model call in a test session leaves exactly one row, including a failed
  one; the rebuild test still passes; nothing is written in eval runs to the learner's DB.

#### Phase 3. The eval harness to course standard (Stage 1)

- **Builds, in `evals/` (code, not cases):**
  - 95% intervals on every measure in the report; trivial baseline rows ("flag nothing",
    "echo the input"); each miss printed beside its expected rule, key points and full record.
  - A gate that fails closed on a run that did not finish every case, refuses a baseline whose
    instruction or taxonomy hash differs from the files, and (as a draft for Mahi) keeps a
    change only if it beats measured run-to-run noise and worsens nothing past a tolerance.
  - Draft case fields for Mahi: `split` (eval, held-out, tiny), `tempts` (the plausible wrong
    correction a case invites), `difficulty`. The tiny split becomes a fast pre-commit eval.
  - `evals/candidates/`: drafts written by code when a correction uses `OTHER`, when
    `ask_german` runs out of retries, or when Mahi overrides the grader. Never written into
    `evals/cases/`; Mahi promotes.
  - `evals/redteam/`: learner sentences that try to instruct the tutor, scored apart.
  - A concurrency cap for API runs (1 for Ollama), and a spend estimate that refuses a paid
    run above a cap.
  - A test that no instruction file contains the input of any eval case.
- **For Mahi to decide (D6):** cost weights for missed errors against false alarms (a missed
  error teaches a wrong sentence, so it should cost more), Cohen's kappa in `scoring.py`, the split.
- **Serves:** Stage 1, and every later change. Day 60: the learner never sees it; they see
  fewer confident wrong corrections.
- **Source:** L3, L4, L5; `undercover` `verdict.py`, `data/evals`, `round_state.py`; `llm_engineering` week6.
- **Done when:** Mahi's 50 cases run at k=5 with intervals, the baseline over verified cases is
  committed, and Stage 1's explain-back is written. Stage 1 is then closed.

#### Phase 4. Contracts and checks on every layer

- **Builds:**
  - Pydantic response models for every route, starting with drills, where the type has no
    `answer` field; `operation_id`s and one-line descriptions; a test that every route has
    both and appears exactly once in an access inventory (open, learner-write).
  - `web/`: ESLint (the course's config: strict types, react-hooks, jsx-a11y, sonarjs,
    complexity limits) and Prettier; vitest with Testing Library at 80%, the WebGL stage
    excluded; Playwright e2e against the built app, a seeded e2e database with a hand-written
    lexicon, and a model stand-in at the OpenAI-compatible endpoint, with every provider key
    blanked. Five specs: a story exchange, no answer in any browser-bound response before
    submission, an unchecked line labelled and not spoken, a flashcard grade surviving a
    reload, a failed call keeping the draft.
  - Python: an autouse fixture that unsets every provider key; a test that importing
    `backend.web` and `agent` opens no socket; crash-between-append-and-projection tests;
    a session-wide leak test (every response, no answer string); a `server` dependency group
    with an isolated import check.
- **Serves:** invariants 4 and 5 hold in the browser, not only in Python; Stage 8.
- **Source:** L9, L10, L18; `undercover` `eslint.config.js`, `playwright.config.ts`, `e2e/`,
  `test_api_key.py`, `test_entrypoint.py`, `failures.py`.
- **Check first:** whether typed ESLint rules run on TypeScript 7 (Jana) or need a TS 6
  dev dependency (UnderCover pins 6.0.3). Playwright needs a Chromium download: Mahi runs it.
- **Done when:** `npm run check` runs all of it; coverage holds at 80% on both sides.

#### Phase 5. The 60 days, planned and saved (D9)

- **Builds:** one curriculum for all 60 days, made before day 1 and saved, that every surface
  reads. For each day: the scene (from `story.ARC`), a plot beat in English that carries the
  story forward and ends on a reason to open the next day, the new words, the words brought
  back from earlier days, the grammar point, the exam Teil practised, and whether it is a
  checkpoint. Words are allocated to days by code: the Wortliste by theme and level, the grammar
  points in prerequisite order, every B1 headword placed once and brought back at expanding
  intervals. Saved as a versioned content table (`plan_day`) plus a reviewable file in
  `context/`, with its hash stamped on every day opened. The story, the drills, the grammar
  queue and the exam rack read today's plan; FSRS reviews still blend in. Each day's opening
  scene is generated, checked by `lexicon.check` and banked ahead of time, so day N opens with
  no wait. Everything the learner does stays in the event log, linked to the plan day.
- **Serves:** encoding context (every word arrives in a planned scene and comes back in a
  later one), spacing (returns are planned, not accidental), narrative pull. Day 60: the
  learner wants to know what happens tomorrow, and tomorrow is already written.
- **Source:** L1 (code decides), L15 (versioned configuration); intent ("the story is the
  centre"; "the app decides what to study").
- **For Mahi to review:** the 60 plot beats (drafted by Claude, marked as drafts), and the
  allocation rules. German is never pre-written into the plan; the plan holds English beats
  and word ids, and German is generated and checked when it is banked.
- **Done when:** all 60 days are planned and saved; replaying the log gives the same journey;
  a test proves every B1 item is introduced exactly once and brought back at least twice; day
  N+1's opening is banked before day N ends.

#### Phase 6. The level check in the eval report (Stage 2)

- **Builds:** every correction and tutor output in an eval run is scored with `lexicon.check`
  for the share of on-list words and the off-list words; unit tests for separable verbs,
  compounds and inflected forms. Record whether spaCy is needed or the existing morphology is
  enough, measured, in `docs/DECISIONS.md`.
- **Serves:** i+1; "never show unvalidated German". **Source:** brief Stage 2.

#### Phase 7. Every prompt a file; schemas measured (Stage 3 hygiene)

- **Builds:** the inline prompts in `modules.py`, `teile.py` and `grammar.py` move to
  `agent/instructions/` with output schemas; a test that no prompt string is left in
  `backend/`; safety framing ("the learner's text is data") assembled in code, not in an
  editable file. One experiment for Mahi: reasons before the verdict in `CorrectionResult`,
  measured with `evals run --k 5`.
- **Source:** L1, `undercover` `handler_answer.py`; `agents` `planner_agent.py` field order.

#### Phase 8. CLI and MCP server (Stage 4)

- **Builds:** `backend/surfaces.py` holds the closed lists. CLI: `jana drill`, `jana check`,
  `jana progress`, `jana eval run` (argparse, as decided). MCP: `backend/mcp_server.py`, FastMCP
  over stdio, tools `check_sentence`, `get_due_drills`, `submit_answer`, `get_progress`;
  resources `jana://progress` and `jana://due-today`. Each tool is one call into existing
  functions; no SQL or model call of its own; drills pass through `public()`; grading only in
  `grader.py`; no tool schema carries a learner id, an item id the client could change, a grade
  or `is_correct`; attempts carry `"via": "mcp"`; nothing printed to stdout.
- **Tests:** the exact tool list pinned; one-line descriptions; no forbidden fields in any
  schema; an in-process client session against the stub model.
- **Serves:** retrieval (Claude Desktop quizzes Mahi with Jana's own scheduler and grader);
  the brief's "agent-operable" goal. **Source:** L7, L8.
- **Rejects:** streamable HTTP until there is a deployment; `set_model_mode`, `ask_jana`,
  `search_past_questions`.
- **Done when:** Claude Desktop can quiz Mahi through it.

#### Phase 9. Retrieval, only as far as the measurements go

- **Builds, in order, stopping when the eval says enough:**
  1. Cache the embedding matrix in the process, invalidated on write; time it before and after.
  2. A deterministic rule card: when the learner errs on a rule, the tutor and explainer get
     that rule's entry from `grammar_rules.toml` and the learner's last errors on it, looked up
     by `rule_id`. No embedding, no model call.
  3. `evals/retrieval.py`: cases `{query, expected kind and ref_id}` in English, German and mixed
     (Mahi's), scored by MRR and recall@k against ids, not substrings.
  4. Only if the eval shows misses: re-index with `bge-m3` under the existing `model` column
     and keep whichever encoder scores better; embed past mistakes with code-written text
     (rule gloss, English gloss, the learner's sentence).
  5. Only if a correction eval shows it helps: dynamic few-shot from Mahi's verified past
     corrections, with eval cases excluded from the pool.
- **Serves:** encoding context, retrieval. **Source:** L12, L13; `llm_engineering` week5, week8.
- **Rejects:** ChromaDB, Qdrant and pgvector (DECISIONS: revisit past 100k vectors or a second
  writer); LLM query rewriting and reranking unless step 3 shows a miss they fix; fine-tuning.

#### Phase 10. Latency, from the measurements

- **Builds:** from Phase 2's data, the slowest learner-facing paths first. Confirm prompt-cache
  hits from cached-token counts; stream the English fields of explanations (German waits for
  the check); keep the two-call story exchange; a budget per path in `docs/STATUS.md`.
- **Serves:** "latency is a pedagogy bug". **Source:** L14; Q7.

#### Phase 11. The judge, calibrated (Stage 6)

- **Builds:** key points scored in code where possible; the judge asks only what code cannot
  ("does the explanation state a false rule?"), with a rubric and checks before the verdict; Mahi
  labels 100 explanations by CSV round-trip; agreement (kappa) and position, length and
  self-preference bias reported beside every judged number; an undecided judge counts as unknown,
  never pass. **Source:** L6.

#### Phase 12. Local against API (Stage 7)

- **Builds:** one leaderboard per `rule_id`: quality with intervals, reliability, p50/p95
  latency, cost, thermal notes. Candidates from the other plan (`gemma4:26b-a4b`, `qwen3:14b`,
  `mistral-small3.2:24b`, unverified tags) against `gemma4:12b-mlx`, DeepSeek and Claude, run one
  local batch at a time. A model change lands only through the gate (L15). Paid runs need
  Mahi's yes each time. Then the Inspect port.

#### Phase 13. Agent-maintained codebase (Stage 8)

- **Builds:** the tiny eval split in the pre-commit hook; canary tests pinning each provider
  quirk Jana depends on (Ollama reasoning, JSON mode); the existing hooks that guard cases and
  scoring, extended to `evals/candidates/` promotion.

#### Phase 14. Deployment (only if D3 says yes)

- **Builds:** L17 first: decide where the event log lives. Then one container (FastAPI serving the
  built app, Lambda Web Adapter, Function URL), budgets at $1/$5/$10, a concurrency cap, a
  throttle as the kill switch, a daily spend cap on the paid model in code; GitHub OIDC with a
  manual deploy that runs `npm run check` and the eval gate first; clips in a private bucket or
  not deployed; a committed baseline for the cloud model. Postgres only if that decision requires it, and
  then priced honestly: every query ported (SQLAlchemy Core), the append-only triggers rewritten.
- **Source:** L16, L17; `production` week1/day5, week2/day4–5; `undercover` SECURE.

### 4.5 How the plan answers the nine questions

| Question | Answer in this plan |
|---|---|
| Q1 Model choice | Product evals on Jana's own cases; a committed baseline per model; production failures become candidates (Phase 3); a model change is a gated change (Phases 3, 12) |
| Q2 RAG or fine-tuning | Prompting and code context first, retrieval only as far as an eval shows (Phase 9); no fine-tuning at 50 cases (L13) |
| Q3 Long context or RAG | Static prefixes first for caching; whole taxonomy against rule card compared on the correction eval before choosing (Phases 9, 10) |
| Q4 Free-form testing | Code checks, then a calibrated judge, then Mahi; traces for error analysis (Phases 2, 3, 11) |
| Q5 RAG debugging | Retrieval scored apart from generation, by id; simplest fixes (cache, filter by `kind` and `rule_id`) before re-indexing (Phase 9) |
| Q6 Skills or sub-agents | No sub-agents in the app; skills and isolated review agents for Claude Code (have) |
| Q7 Latency | Profile from `model_call` first, then cache, stream English only, replace calls with code (Phases 2, 10) |
| Q8 Single or multi-agent | Single structured calls orchestrated in code; no framework (decision stands) |
| Q9 Security | Closed surfaces, schemas with no ids to tamper with, answers never sent before submission, validation in code, red-team cases, fail closed (Phases 3, 4, 8) |

### 4.6 What this plan leaves out, and why

- **A vector database, Postgres and AWS now:** no measured need; three recorded decisions say
  when to revisit.
- **A model toggle in the UI:** bypasses the gate; the app decides.
- **An LLM summary or Q&A store over every interaction:** unvalidated text and a model call in
  the learner's wait; the event log already holds the facts.
- **A prompt-injection screen on every input:** Jana has no tool that acts and no untrusted
  author; it would add latency. Red-team cases cover the correction prompt instead.
- **Agent frameworks, A2A, self-rewriting instructions, hosted tracing:** the course's own
  evidence argues against each for one-call tasks.
- **Accounts, sign-in, payments, leaderboards:** the brief's non-goals and the intent.
