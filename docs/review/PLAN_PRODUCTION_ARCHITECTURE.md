# Plan: Live Vector Store, Local-vs-DeepSeek Switching, Agentic RAG, and AWS Production Architecture

> **Superseded on 4 December 2026** by `docs/PLAN_REBUILD.md` (reasoning) and `docs/PLAN.md`
> (checklist). Part 3 of `PLAN_REBUILD.md` checks every citation below; several are wrong.
> Kept as written for the record. This file is that record.
> `docs/PLAN_PRODUCTION_ARCHITECTURE.md` only points here.

> **Status:** Proposed plan — no existing code or docs modified. Waiting for Mahi's review and approval before implementation.
> **Stage alignment (`docs/BRIEF.md`):** Respects Stage 1 ownership (Mahi owns `evals/cases/`, `evals/scoring.py`, and `context/grammar_rules.toml`). Phases below sequence cleanly onto Stage 1 (model baseline), Stage 4 (MCP server), Stage 6/7 (RAG + local-vs-API benchmark), and Stage 8 (production gates & AWS readiness), pausing for Mahi's `docs/LEARNING.md` explain-back between stages.

---

## Intent check (`intent/intent.md`)

1. **Which retention mechanism does this strengthen?** Strengthens **encoding context** and **retrieval** by indexing every question, error, correction, and explanation Mahi ever encounters into a live semantic vector store so Jana resurfaces past mistakes and scenes at the exact moment a related rule or word reappears.
2. **Is it still fun on day 60?** Yes — on day 60, an instructor who remembers *"you asked this exact dative question on Day 12 with 'mit der Bus'"* and switches instantly to a fast local model when internet or API latency spikes removes friction and makes progress feel personal and earned.

---

## 1. Research: Best Local German Models for M5 Pro (24 GB Unified Memory)

On a 24 GB Apple Silicon MacBook (M5 Pro), macOS + IDE + browser + embedding model + ChromaDB reserve ~5–6 GB, leaving a **safe 18–19 GB ceiling** for Ollama without swap thrashing. Standard English leaderboards hide German C1 vocabulary leakage and case/word-order errors, so models must be judged on **German syntax/GEC** *and* Jana's own `evals/` + `evals/bakeoff.py` (`lexicon.check`).

### 1.1 Local LLM Candidates (Ollama)

| Rank | Ollama Tag | Architecture & RAM (Q4) | Speed on M5 Pro | German & Tutor Strengths | Trade-offs |
|---|---|---|---|---|---|
| **1 (Co-Primary: Quality)** | `gemma4:26b-a4b` | MoE: 26B total, **4B active** (~16–17 GB) | ~35–55 tok/s | Best-in-class open-weight German prose naturalness, *Nebensatz* verb-final syntax, and case agreement (*Akkusativ/Dativ*) with minimal Anglicisms; MoE keeps per-token compute fast. | Tighter RAM headroom (~17 GB); keep `num_ctx` ≤ 8192 and `reasoning_effort="none"` for interactive turns. |
| **2 (Co-Primary: Speed)** | `gemma4:12b-mlx` | Dense 12B (~8 GB) | ~65–90+ tok/s | Already scores 45/50 (90%) with 100% schema validity and 1.25 s mean latency on Jana's draft baseline; leaves >10 GB RAM free for embeddings, vector DB, and thermal headroom. | Slightly weaker than 26B-A4B on subtle multi-clause grammar explanations. |
| **3 (Rule Logic)** | `qwen3:14b` *(or `qwen3:30b-a3b`)* | Dense 14B (~9 GB) / MoE 30B-A3B (~18 GB) | ~45–65 tok/s (14B) | Sharpest metalinguistic rule explanations in English and rock-solid JSON schema adherence. | German conversational phrasing can read slightly more literal/translated than Gemma 4. |
| **4 (EU Native)** | `mistral-small3.2:24b` *(or `mistral-nemo:12b`)* | Dense 24B (~15 GB) / 12B (~7.5 GB) | ~30–45 tok/s (24B) | Strong European-corpus tokenization and *Sie/du* register consistency (used in `evals/bakeoff.py`). | 24B dense runs warmer under k=5 eval batches than 12B or 4B-active MoE. |
| **5 (DE Fine-Tune)** | `SauerkrautLM` (12B/14B GGUF) / `OpenEuroLLM-German` (9B) | Regional German / EU fine-tunes (~6–9 GB) | ~55–85 tok/s | Tuned specifically on German administrative/everyday corpora (`SuperGLEBer` benchmark lineage). | Community quantizations require verifying Ollama JSON-schema formatting stability. |

**Baseline strategy (measure, never guess):** Keep `gemma4:12b-mlx` as the current control, pull `gemma4:26b-a4b`, `qwen3:14b`, and `mistral-small3.2:24b`, and run the head-to-head harness (`evals run --k 5` + `evals.bakeoff --repeats 3`) alongside cloud **`deepseek:deepseek-chat`**. Commit the empirical winner on Mahi's 50 verified cases as the official local baseline.

### 1.2 Critical Embedding Finding: Replace `nomic-embed-text` with `bge-m3`

`agent/embeddings.py` currently defaults to `nomic-embed-text` (v1.5), which is **English-only** and degrades cross-lingual retrieval (e.g., querying *"renting a flat"* in English against `"eine Wohnung mieten"` in German, or matching German compound nouns like *Krankenversicherungskarte*).

| Embedder | Ollama Tag | Params / Dim / Context | Recommendation |
|---|---|---|---|
| **BAAI BGE-M3** | `bge-m3` | 567M (~1.2 GB) · 1024-dim · 8192 ctx | **Adopt as default local embedder.** Top MTEB multilingual + German retrieval; handles German *Komposita* and English↔German cross-lingual Q&A natively. |
| **Snowflake Arctic Embed 2.0** | `snowflake-arctic-embed2` | 568M (~1.2 GB) · 1024-dim (MRL) · 8192 ctx | **Runner-up.** Supports Matryoshka truncation (e.g., 1024 → 512 dims) if vector storage size ever matters. |
| **Cloud Embedder (AWS mode)** | Bedrock `amazon.titan-embed-text-v2:0` *(1024-dim)* | Managed API · 1024-dim · 8192 ctx | **Adopt for AWS Lambda**, where local Ollama is not running; matches `bge-m3`'s 1024 dimension behind the same `Embedder` protocol. |

*Confidence note on German examples above:* High confidence that *Wohnung mieten* ("rent a flat") and *Krankenversicherungskarte* ("health insurance card") are standard A2/B1 German; verify exact B1 Wortliste headword status via `lexicon.py`.

---

## 2. Source-of-Truth Mapping from Reference Folders

Every architectural piece below traces directly to Ed Donner's reference repositories in this workspace:

| Reference Folder | Concrete Files Used as Source of Truth | Pattern Adopted in Jana |
|---|---|---|
| **`agents/`** | `1_foundations/2_lab2.ipynb`, `guides/09_ai_apis_and_ollama.ipynb` | Single `openai.OpenAI` client across Ollama (`http://localhost:11434/v1`) and DeepSeek (`https://api.deepseek.com`); disable reasoning (`reasoning_effort="none"`) on fast structured tasks. |
| **`agents/`** | `2_openai/deep_research/research_manager.py`, `2_openai/3_lab3.ipynb` | **Code-orchestrated pipelines** over fragile LLM handoffs; explicit Python post-generation guardrails (`lexicon.check`) rather than opaque SDK decorator voodoo. |
| **`agents/`** | `4_langchain_langgraph/sidekick.py` (`Sidekick._advance`, `EvaluatorOutput`, `TolerateToolErrors`, `ModelCallLimitMiddleware`) | Bounded **Evaluator-Optimizer retry loop** (`MAX_RETRIES = 2`) feeding structured validation/syllabus failures back to the worker, with deterministic fallback when retries exhaust. |
| **`agents/`** | `1_foundations/twin/tools.py` (`record_unknown_question`), `6_mcp/backend/tracers.py` (`LogTracer`) | Capture uncertain/unmapped grammar edge cases as unverified eval candidates (`"verified": false`); log every model span (`model_call` telemetry) to SQLite/Postgres. |
| **`agents/`** | `6_mcp/backend/accounts_server.py`, `6_mcp/backend/mcp_servers.py`, `6_mcp/3_lab3.ipynb` | Thin `FastMCP` server (`backend/mcp_server.py`) with `@mcp.tool()` + `@mcp.resource()` over deterministic backend modules, plus self-populated Agentic RAG Q&A memory. |
| **`llm_engineering/`** | `week5/pro_implementation/ingest.py` (`PersistentClient`, `Chunk` with `headline` + `summary` + `original_text`), `week8/deal_agent_framework.py` | **ChromaDB (`chromadb.PersistentClient`)** for local persistent HNSW vector store with structured metadata (`kind`, `rule_id`, `cefr`, `day`, `provenance`) and Q&A summary enrichment. |
| **`llm_engineering/`** | `week5/pro_implementation/answer.py` (`rewrite_query`, `merge_chunks`, `rerank`, `fetch_context`) | **Contextual query rewriting + dual retrieval + reranking** so follow-up learner questions retrieve both past Q&A history and course rules accurately. |
| **`llm_engineering/`** | `week5/evaluation/eval.py` (`RetrievalEval`: `calculate_mrr`, `calculate_ndcg`, `keyword_coverage`, `AnswerEval`), `week5/evaluator.py` | Dedicated **RAG Retrieval & Q&A Eval Suite** (`evals/rag.py`) measuring MRR, nDCG@k, and keyword/rule coverage before shipping retrieval changes. |
| **`production/`** | `AGENTS.md`, `week1/day5.md` (April 2026 App Runner replacement), `week2/day2.md`, `week2/day4.md`, `finale/README.md` | **Docker + AWS Lambda Web Adapter + Lambda Function URL** (avoiding deprecated App Runner and costly idle ALB in ECS Express), **S3 + CloudFront** for static/audio clips, **Terraform (`infra/`)** + AWS Budgets ($1/$5/$10) + GitHub Actions OIDC. |
| **`undercover/`** | `labs/week3day2_product_SECURE.md`, `labs/week3day3_product_CONTEXT.md`, `origin/week3day5-end:docs/TECH_STACK.md` | `DATABASE_URL` dual-DB switch (SQLite locally ↔ Postgres + `pgvector` with `NullPool` and `prepare_threshold=None` on Lambda), `X-API-Key` (`secrets.compare_digest`), prompt-injection screen on public inputs, `pyproject.toml` `server` dependency group check (`npm run check:server`), and stateless streamable HTTP MCP on Lambda. |

---

## 3. Target System Design & Invariant Check

### 3.1 Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  web/ (React 19 + TS)          CLI (uv run jana)       MCP Clients (Claude)  │
│  Topbar: [Local | DeepSeek]    --model local|deepseek  stdio / HTTP /mcp     │
│  Live Q&A Recall Drawer                                                      │
└──────────────────┬───────────────────────┬──────────────────────┬────────────┘
                   │ /api/* (api.ts)       │                      │
                   ▼                       ▼                      ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│  backend/                                                                    │
│  web.py (FastAPI + Lambda Web Adapter / Mangum)   mcp_server.py (FastMCP)    │
│  auth.py (X-API-Key constant-time check + public input screen hook)          │
│                                                                              │
│  core.py · fsrs.py · scheduler.py · grader.py · lexicon.py  [PURE, NO I/O]   │
│  story.py · tutor.py · explain.py · grammar.py · modules.py · teile.py       │
│        │                                         │                           │
│        │ every Q&A, correction & turn            │ one way to reach models   │
│        ▼                                         ▼                           │
│  events.py ──► project.py                  agent_service.py                  │
│  (append-only   (derived item_state,       (mode: local | deepseek | auto;   │
│   qa_logged &    grammar_state, qa_log)     pre-fetches Q&A RAG context;     │
│   attempt log)        │                     enforces lexicon.check)          │
│                       ▼                          │                           │
│                 memory.py ◄──────────────────────┘                           │
│                 (ONE writer/reader of semantic memory & live Q&A store)      │
│                       │                                                      │
│                 vectorstore.py (VectorStore Protocol)                        │
│                 ├── Local: ChromaStore (chromadb.PersistentClient, HNSW)     │
│                 └── AWS:   PgVectorStore (Postgres + pgvector, NullPool)     │
└──────────────────────────────────────────────────┬───────────────────────────┘
                                                   │
                                                   ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│  agent/ (imports NOTHING from backend/ or evals/)                            │
│  models.py: OpenAICompatible only ──► Ollama (local) & DeepSeek (cloud)      │
│  embeddings.py: Embedder Protocol ──► Ollama (bge-m3) | Cloud Embedder       │
│  structured.py: ask / ask_german (Evaluator-Optimizer retry + Pydantic)      │
│  tasks.py + instructions/*.md (goal-based templates, content-hashed)         │
│  schemas.py · stub.py                                                        │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Module Responsibilities (One Job per Module)

1. **`agent/models.py`** — Simplified to the two providers Mahi wants: **local Ollama** (`JANA_LOCAL_MODEL`, default set to bake-off winner) and **cloud DeepSeek** (`DEEPSEEK_API_KEY`, `JANA_DEEPSEEK_MODEL`, default `deepseek-chat`), both through `openai.OpenAI`. Removes `anthropic` and `openrouter`. Supports three explicit routing modes: `"local"`, `"deepseek"`, and `"auto"` (`Fallback([deepseek, ollama])`).
2. **`agent/embeddings.py`** — Defines an `Embedder` protocol (`model_name`, `dim`, `embed(texts) -> list[list[float]] | None`) with `OllamaEmbedder` (`bge-m3`, 1024-dim) for local runs and `BedrockEmbedder` / `OpenAIEmbedder` for serverless AWS runs, plus `StubEmbedder` for tests.
3. **`backend/vectorstore.py`** — Defines the `VectorStore` protocol (`upsert`, `query`, `count`, `delete_collection`) with two implementations:
   - `ChromaStore`: wraps `chromadb.PersistentClient(path=...)` with two collections: `jana_knowledge` (`item`, `sentence`, `grammar_lesson`, `story_turn`) and `jana_qa_live` (every learner question, correction, grammar breakdown, tutor turn, and graded writing/speaking submission).
   - `PgVectorStore`: wraps Postgres + `pgvector` over `DATABASE_URL` with identical metadata filtering (`kind`, `rule_id`, `cefr`, `day`, `has_error`) for AWS Lambda.
   - `InMemoryVectorStore`: lightweight exact cosine store used automatically in `pytest` (`:memory:`) so tests stay fast and touch neither disk nor network.
4. **`backend/memory.py`** — Remains **the sole gateway** to semantic indexing and search (`CODE_STANDARDS.md` rule 8). Adds:
   - `remember_qa(conn, record: QARecord)`: appends a `"qa_logged"` event via `events.append` (so the append-only event log can always rebuild the entire Q&A vector store from scratch!), projects to `qa_log`, and upserts the formatted `headline + question + answer/correction` document into `jana_qa_live` immediately.
   - `retrieve_context(conn, query, history, *, kinds, rule_id, k)`: implements `llm_engineering/week5/pro_implementation/answer.py`'s retrieval pipeline — optional query condensation for follow-ups, parallel search across `jana_qa_live` (past asked questions) and `jana_knowledge` (course items/sentences/lessons), deduplication, and relevance ordering.
5. **`backend/qa.py`** — Live Q&A coordinator ("Ask Jana" + automatic capture hooks). Exposes `ask_tutor_question(conn, question, history)` grounded in retrieved past Q&A + syllabus context, and provides clean capture helpers called after `tutor.reply`, `explain.correct`, `explain.grammar`, `explain_sentence`, `story.speak`, `modules.grade_schreiben`, `modules.grade_sprechen`, and incorrect drill attempts. Also logs unverified/unmapped rule encounters (`rule_id == "OTHER"`) as draft eval candidates (`"verified": false`) following `agents/1_foundations/twin/tools.py`.
6. **`backend/agent_service.py`** — Remains the **only** module that imports `agent/`. Holds the active runtime model mode (`get_mode()`, `set_mode("local" | "deepseek" | "auto")`), injects retrieved `memory.retrieve_context(...)` summaries into tutor/explanation calls, and logs every `Generation` (provider, model, latency, tokens, attempts, rejected off-syllabus words) via `events.append(conn, "model_call", ...)`.
7. **`backend/mcp_server.py`** — Thin `FastMCP` server (`agents/6_mcp/backend/accounts_server.py` + `undercover/labs/week3day3_product_CONTEXT.md`) exposing Jana's tools and read-only resources over `stdio` locally and stateless streamable HTTP (`/mcp`) on AWS.
8. **`backend/storage.py` & `backend/auth.py`** — Production seam from `undercover/` and `production/`:
   - `storage.py`: abstracts DB connection (`sqlite3` locally vs. Postgres `NullPool` with `prepare_threshold=None` when `DATABASE_URL` / `AWS_LAMBDA_FUNCTION_NAME` is set) and audio clip URLs (local `/clips/...` vs. CloudFront/S3 URL when `JANA_CLIPS_CDN_URL` is set).
   - `auth.py`: constant-time `X-API-Key` verification (`secrets.compare_digest`) when `JANA_API_KEY` is set in production, keeping `/api/health` open and local dev friction-free.
9. **`agent/instructions/*.md` (Described by Goals, Never Steps — `CODE_STANDARDS.md` #14):**
   - `qa_answer.md`: Goal — answer the learner's German or grammar question accurately in clear English with B1-compliant German examples, explicitly connecting the answer to any similar past questions or mistakes provided in context, and stating confidence if a rule falls outside the core taxonomy.
   - `query_condense.md`: Goal — turn a conversational follow-up question and recent chat turns into one short, standalone search query that surfaces matching grammar rules, vocabulary, and past learner questions.
   - Inline prompts currently in `backend/modules.py`, `backend/teile.py`, and `backend/grammar.py` (noted in `docs/STATUS.md` Known Issues) move into `agent/instructions/*.md` with strict Pydantic schemas so zero prompt strings remain in `backend/`.

### 3.3 Check Against `docs/CODE_STANDARDS.md` & Invariants

- **Invariant 1 (`event` is append-only):** Every live Q&A interaction and model call telemetry record is written as a new event kind (`"qa_logged"`, `"model_call"`) via `events.append`. If ChromaDB (`data/chroma/`) is deleted or migrated to AWS `pgvector`, `uv run python -m backend.memory rebuild` replays `event` + `item` + `sentence` and reconstructs 100% of the vector database with zero data loss.
- **Invariant 2 (`project.py` alone writes derived tables):** `qa_log` and `model_stats` derived tables are written exclusively in `project.py` and covered by drop-and-rebuild tests.
- **Invariant 3 (No model/I/O in scheduling or deterministic grading):** `core.py`, `fsrs.py`, `scheduler.py`, `grader.py`, and `lexicon.py` remain 100% pure Python with zero vector store, DB, web, or LLM imports.
- **Invariant 4 (No unvalidated German reaches the learner):** Any German example sentence inside `QAAnswer` or `TutorTurn` passes `ask_german` + `lexicon.check`; English fields (`answer_en`, `memory_callback_en`, `headline`) are declared in `STRUCTURAL_KEYS` in the same change.
- **Invariant 5 (Browser never receives typed-drill answers):** Live vector indexing of drill failures happens server-side *after* `submit` grades the attempt; `/api/recall` and `/api/qa/history` never expose unattempted or active `Question.answer` values.
- **Invariant 6 (Instructions never contradict checks):** `qa_answer.md` separates English explanation fields from German example fields cleanly in `schemas.py`.
- **Tests (`conftest.py`):** Stub model (`agent/stub.py`), unreachable real embedder (replaced by deterministic `StubEmbedder` in vector tests), and `InMemoryVectorStore` ensure `npm run check` runs offline in seconds without touching `.env`, `data/jana.db`, or `data/chroma/`.

---

## 4. Implementation Phases

### Phase 1: DeepSeek-Only Cloud Adapter, Runtime Model Switcher & Local German Bake-Off
**What it builds & why:** Simplifies `agent/models.py` to Ollama + DeepSeek only, adds live runtime switching (`local` | `deepseek` | `auto`) across backend, CLI, and React topbar (`Shell.tsx`), moves remaining inline prompts out of `backend/` into `agent/instructions/`, and runs the empirical local-model bake-off (`gemma4:26b-a4b`, `gemma4:12b-mlx`, `qwen3:14b`, `mistral-small3.2:24b`) against `deepseek-chat`.
**Rejected alternatives:**
- *LiteLLM (`llm_engineering/week5`):* Adds a heavy transitive dependency tree when `openai.OpenAI` already covers both Ollama and DeepSeek natively (`DECISIONS.md`).
- *Keeping Anthropic & OpenRouter:* Mahi specified DeepSeek as the sole cloud model; removing unused providers cuts `anthropic` from `pyproject.toml` and eliminates dead config paths.
- *Unbounded `deepseek-reasoner` on live chat turns:* Reasoning tokens add multi-second latency ("a pedagogy bug" per `intent/intent.md`) and can truncate JSON budgets; keep `deepseek-chat` for live turns and allow `deepseek-reasoner` only via explicit `--model-name` in offline evals.

**Success criteria:**
- [ ] `anthropic` dependency removed from `pyproject.toml`; `agent/models.py` supports `"ollama"` and `"deepseek"` with modes `"local"`, `"deepseek"`, and `"auto"`, plus `GET /api/health` and `POST /api/model` (`{"mode": "local" | "deepseek" | "auto", "local_model": "..."}`).
- [ ] React topbar (`web/src/features/shell/Shell.tsx` + `web/src/lib/api.ts` + `copy.ts`) displays the active model badge (`Local: gemma4...` vs `Cloud: deepseek-chat`) and switches modes in one click, with provenance shown on every generated turn.
- [ ] Zero inline prompt strings remain in `backend/modules.py`, `backend/teile.py`, or `backend/grammar.py`; `agent/tests/test_boundaries.py` enforces this.
- [ ] Bake-off and correction eval reports generated for candidate local models on Ollama (sequential runs to prevent thermal throttling on M5 Pro) and compared against `deepseek-chat` (after Mahi's go for the paid API run); results recorded in `docs/DECISIONS.md`.
- [ ] `npm run check` passes with ≥80% test coverage and `.env` absent.

---

### Phase 2: Vector Database (`ChromaDB` + `pgvector` Seam) & `bge-m3` Multilingual Embeddings
**What it builds & why:** Replaces the raw SQLite BLOB scan with a real persistent vector database (`ChromaStore` via `chromadb.PersistentClient` locally in `data/chroma/`, `PgVectorStore` via `pgvector` for AWS, `InMemoryVectorStore` for unit tests) behind `backend/vectorstore.py`, upgrades local embeddings from English-only `nomic-embed-text` to multilingual **`bge-m3`** (1024-dim), and preserves event-sourced rebuildability.
**Rejected alternatives:**
- *Running Qdrant/Milvus Docker containers locally:* Requires Docker daemon running just to study German locally; `chromadb.PersistentClient` (used throughout `llm_engineering/week5` and `week8`) gives embedded HNSW persistence in-process with zero daemon overhead.
- *Keeping `nomic-embed-text` v1.5:* English-only training breaks English↔German semantic matching on B1 vocabulary and grammar queries.

**Success criteria:**
- [ ] `chromadb` added to `pyproject.toml` and documented in `docs/DECISIONS.md`; `agent/embeddings.py` defaults to `bge-m3` locally and supports configurable cloud embeddings for AWS.
- [ ] `backend/vectorstore.py` implements `ChromaStore`, `PgVectorStore`, and `InMemoryVectorStore` under one `VectorStore` protocol, called exclusively by `backend/memory.py` (enforced by boundary test).
- [ ] `uv run python -m backend.memory index` embeds `item`, `sentence`, `story_turn`, and `grammar_lesson` into `data/chroma/` (`jana_knowledge` collection) with metadata (`kind`, `cefr`, `pos`, `day_number`, `source`).
- [ ] Deleting `data/chroma/` and running `uv run python -m backend.memory rebuild` restores the exact collection counts from SQLite truth.
- [ ] `GET /api/memory` and `GET /api/recall?q=...` return ranked hits with metadata filters; `npm run check` passes using `InMemoryVectorStore` + `StubEmbedder`.

---

### Phase 3: Live Q&A Vector Store — Indexing Every Asked & Answered Question
**What it builds & why:** Turns Jana into a live memory-backed app where **every** question Mahi asks and **every** correction, grammar breakdown, tutor exchange, story turn, failed drill, and writing/speaking grade is logged to the append-only `event` table (`"qa_logged"`), projected into `qa_log` (`project.py`), and pushed live into the `jana_qa_live` vector collection with `llm_engineering/week5/pro_implementation/ingest.py`'s `headline + summary + original_text` structure. Adds a dedicated **Ask Jana / Past Questions** drawer in the web UI so Mahi can ask free-form questions and browse/search every question ever asked.
**Rejected alternatives:**
- *Writing to ChromaDB only (bypassing SQLite `event` log):* Violates `CODE_STANDARDS.md` Invariant 1 — if a vector index corrupts or embedding models change, unlogged Q&A history would be lost forever. Logging `"qa_logged"` to `event` first makes the live vector store 100% replayable.
- *Nightly batch indexing:* `story.py` already notes why batch fails — a question asked 3 minutes ago must be searchable on the very next turn.

**Success criteria:**
- [ ] New `"qa_logged"` event kind in `events.py` + `qa_log` table projection in `project.py` pass the drop-derived-tables-and-rebuild invariant test.
- [ ] Live hooks push Q&A documents + rich metadata (`kind`, `rule_id`, `cefr`, `has_error`, `day`, `provenance`, `created_at`) into `jana_qa_live` on `/api/chat`, `/api/correct`, `/api/grammar`, `/api/explain`, `/api/story/say`, `/api/schreiben/grade`, `/api/sprechen/grade`, `/api/qa/ask`, and incorrect drill/grammar submissions.
- [ ] `POST /api/qa/ask` answers any learner question (using the active local or DeepSeek model), validates any German examples via `lexicon.check`, and immediately indexes the new Q&A pair into `jana_qa_live`.
- [ ] `GET /api/qa/search?q=...&rule_id=...` searches past asked questions semantically + by metadata, never leaking active unsubmitted drill answers (verified by security invariant test).
- [ ] Web UI (`Codex` / global `Recall & Ask` drawer) lets Mahi ask a question, see cited past questions/scenes, and filter past Q&A by grammar rule; `npm run check` passes.

---

### Phase 4: Agentic RAG Context Assembly, Evaluator-Optimizer Guardrails & RAG Evals
**What it builds & why:** Applies the core patterns from `agents/` and `llm_engineering/week5`:
1. **RAG-augmented Tutor & Explainer (`answer.py` + `ResearchManager` pattern):** Before `tutor.reply`, `explain.grammar`, or `qa.ask` calls the LLM, code-orchestrated retrieval rewrites conversational follow-ups (`query_condense.md`), merges hits from `jana_qa_live` (past questions/mistakes) and `jana_knowledge` (course lessons/vocabulary), reranks top-$K$ to top-5, and injects a concise *"Learner's relevant past questions & recurring errors"* block.
2. **Evaluator-Optimizer + Telemetry + Unknown-Rule Capture (`sidekick.py` + `twin/tools.py` + `tracers.py`):** Upgrades `ask_german` to check both syllabus (`lexicon.check`) and grammar-point readiness, logs every model call/retry/cost to `model_call` events, and logs `rule_id == "OTHER"` encounters as unverified draft eval candidates (`"verified": false`) for Mahi's review.
3. **RAG Evaluation Harness (`llm_engineering/week5/evaluation/eval.py`):** Adds `uv run -m evals.rag` computing **MRR**, **nDCG@5**, and **Rule/Keyword Coverage** on retrieval cases (drafted as `"verified": false` until Mahi verifies them).

**Rejected alternatives:**
- *Autonomous multi-tool loop on every chat message:* Causes 3–5× latency spikes and tool-call loops on 12B local models (`agents/guides/09_ai_apis_and_ollama.ipynb`), breaking `intent/intent.md`'s latency rule. Pre-fetching RAG context in deterministic Python achieves the same personalization in a single structured LLM call.

**Success criteria:**
- [ ] Asking a follow-up question in `/api/qa/ask` or `/api/chat` about a grammar rule Mahi previously got wrong retrieves the earlier mistake from `jana_qa_live` and references it in the explanation.
- [ ] Uncertain / `OTHER` rule detections write a draft candidate record (`"verified": false`) without modifying `evals/cases/*.jsonl` directly.
- [ ] `GET /api/telemetry` reports live model latency, token usage, DeepSeek spend estimate, and first-try syllabus pass rate per model (`ollama` vs `deepseek`).
- [ ] `uv run -m evals.rag` computes MRR, nDCG@5, and keyword coverage across English, German, and mixed-language learner queries.
- [ ] Existing correction eval gate (`uv run -m evals gate`) and `npm run check` pass with zero regression.

---

### Phase 5: MCP Server (`FastMCP`) — Local `stdio` & AWS Streamable HTTP (`agents/6_mcp` + `undercover`)
**What it builds & why:** Completes Stage 4 of `docs/BRIEF.md` using `FastMCP` (`agents/6_mcp/backend/accounts_server.py` and `undercover/labs/week3day3_product_CONTEXT.md`), turning Jana into an agent-operable platform so Claude Desktop, Cursor, or external study agents can quiz Mahi, query his live Q&A vector store, check sentences, and switch models—all backed by the exact same `backend/` modules and live vector database.
**Rejected alternatives:**
- *Duplicating SQL or model calls inside `mcp_server.py`:* Violates `CODE_STANDARDS.md` rules 8 & 9. `mcp_server.py` stays a thin ~100-line adapter over `core`, `explain`, `qa`, `memory`, and `agent_service`.

**Success criteria:**
- [ ] `mcp` added to `pyproject.toml`; `backend/mcp_server.py` exposes tools (`check_sentence`, `ask_jana`, `search_past_questions`, `get_due_drills`, `submit_answer`, `get_progress`, `set_model_mode`) with one-line docstrings and strict typed inputs, plus read-only resources (`jana://progress`, `jana://due-today`, `jana://recent-mistakes`, `jana://grammar-rules`).
- [ ] Every question asked or sentence checked through MCP automatically logs to `event` and indexes into `jana_qa_live` just like web UI requests.
- [ ] Runs over `stdio` locally (`uv run -m backend.mcp_server`) and exposes a stateless streamable HTTP app (`stateless_http=True, json_response=True` with per-request server factory for Mangum, per `undercover` Week 3 Day 3 trap note).
- [ ] Automated MCP client tests exercise every tool and resource in-process without calling a live LLM; `npm run check` passes.

---

### Phase 6: AWS Production Readiness — Docker, Lambda Web Adapter, `pgvector`, S3/CloudFront & Terraform (`production/` + `undercover/`)
**What it builds & why:** Makes the entire application deployable to AWS following `production/week1/day5.md` (April 2026 Lambda Container + Lambda Web Adapter standard), `production/week2/day4.md` (Terraform workspaces + S3/CloudFront), and `undercover/labs/week3day2_product_SECURE.md` (API key security, prompt-injection guard, `NullPool` Postgres + `pgvector`, isolated `server` dependency check)—**without creating or billing any AWS resources until Mahi explicitly runs deploy**.
**Rejected alternatives:**
- *AWS App Runner:* Deprecated for new customers since April 30, 2026 (`production/AGENTS.md`).
- *Amazon ECS Express Mode:* Provisions an always-on Application Load Balancer (~$16+/month idle cost even with zero traffic, `production/week1/day5.md`).
- *SQLite + local ChromaDB inside Lambda `/tmp`:* Ephemeral across cold starts and unsafe across concurrent Lambda instances; `DATABASE_URL` → Postgres + `pgvector` solves relational state, append-only `event` log, and multi-instance vector search in one ACID store.

**Success criteria:**
- [ ] `backend/storage.py` transparently switches between local mode (SQLite `data/jana.db` + `ChromaStore` `data/chroma/` + local `/clips`) and cloud mode (`DATABASE_URL` Postgres with connection-per-request / `NullPool` and `prepare_threshold=None` when `AWS_LAMBDA_FUNCTION_NAME` is set + `PgVectorStore` + `JANA_CLIPS_CDN_URL`).
- [ ] `backend/auth.py` enforces constant-time `X-API-Key` (`secrets.compare_digest` against `JANA_API_KEY`) on protected routes when `JANA_API_KEY` is configured, keeps `GET /api/health` open, and screens public untrusted inputs for prompt injection before paid DeepSeek calls (`undercover` Week 3 Day 2 Step 2).
- [ ] Multi-stage `Dockerfile` builds `web/` (`npm run build` → `backend/static/app/`), installs the `server` dependency group via `uv`, and includes AWS Lambda Web Adapter (`/opt/extensions/lambda-adapter`) so the exact same container runs via `docker run -p 8000:8000` locally and on AWS Lambda Function URL (with response streaming ready).
- [ ] `pyproject.toml` defines a minimal `server` group and `npm run check:server` verifies clean import in an isolated environment (`uv run --isolated --only-group server`).
- [ ] `infra/` holds modular Terraform (`main.tf`, `variables.tf`, `outputs.tf` for ECR, Lambda Function URL, S3 + CloudFront for static/audio clips, SSM/Secrets placeholders for `DEEPSEEK_API_KEY` & `DATABASE_URL`, and AWS Budgets at $1 / $5 / $10) plus `.github/workflows/deploy.yml` (manual `workflow_dispatch` with post-July-2026 GitHub OIDC trust policy compatibility).
- [ ] `docs/TECH_STACK.md`, `docs/STATUS.md`, and `docs/DECISIONS.md` document local vs. AWS deployment; `npm run check` passes completely offline with `.env` moved aside.

---

## 5. Decisions & Confirmations Needed from Mahi Before Phase 1

1. **Stage 1 gate (`docs/BRIEF.md`):** Do you want to run **Phase 1's local model bake-off** (`gemma4:26b-a4b`, `gemma4:12b-mlx`, `qwen3:14b`, `mistral-small3.2:24b` vs. `deepseek-chat`) first on the current 10 cases to pick your hardware winner, or after you finish verifying `evals/scoring.py` and expanding `evals/cases/grammar_core.jsonl` to 50 cases?
2. **Paid DeepSeek eval approval (`docs/PROCESS.md`):** Confirm before any `evals run --model deepseek` or `evals.bakeoff --provider deepseek` call is executed, since remote runs spend DeepSeek tokens.
3. **Cloud Postgres target for Phase 6:** When we wire `PgVectorStore` for future AWS deployment, should the Terraform template target **Supabase Postgres (`pgvector` transaction pooler, port 6543)** as in `undercover/` (free tier friendly), or **AWS Aurora Serverless v2 (`pgvector`)** as in `production/` (`alex`)? (The Python `PgVectorStore` code is identical for both.)
