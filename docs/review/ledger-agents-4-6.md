# Ledger: agents/ weeks 4 to 6 (course files only)

Slice: `agents/4_langchain_langgraph/`, `agents/5_agent_frameworks/`, `agents/6_mcp/`.
`community_contributions` was excluded, as the 4 December update says. Branch: `main`.
Nothing in the course repo was run or edited. Notebooks were read as cell sources (code and
markdown) with a small JSON printer in the scratchpad. Saved outputs and HTML banner markup were
removed.

## 1. Coverage

| | Week 4 | Week 5 | Week 6 | Total |
|---|---|---|---|---|
| Files in slice | 12 | 54 | 41 | **107** |
| Read in full | 11 | 51 | 39 | **101** |
| Skimmed | 0 | 2 | 1 | **3** |
| Skipped | 1 | 1 | 1 | **3** |

Notes on how complete the reading was:
- **Skipped:** `4_langchain_langgraph/sandbox/skills/fleet-slide/logo.png` (binary image),
  `5_agent_frameworks/4_mastra/package-lock.json` and `6_mcp/frontend/package-lock.json`
  (lockfiles).
- **Skimmed:** `3_maf_agno/maf_lab.ipynb` and `3_maf_agno/agno_lab.ipynb` (only the cells that
  differ: headings, Step 1, Step 4 and "the one cool thing"). The other cells repeat the
  five-step template of the Strands and Pydantic notebooks, which were read in full.
  `6_mcp/frontend/src/styles.css`: first 60 of ~300 lines (the theme variables). The rest is
  presentation only.
- **Read with long lines cut off:** `4_lab4.ipynb`, `5_lab5.ipynb` and
  `1_google_adk_a2a/lab.ipynb` were read cell by cell, but single markdown lines over
  ~450 to 500 characters were truncated. Every code cell was read whole.
- **Duplicates counted as read:** `board.py` appears 4 times (`1_google_adk_a2a`,
  `2_strands_pydantic`, `3_maf_agno`, `5_agent_loop`). I read it once and checked the other
  three by md5: all 4 match. `workspace/notes.txt` appears 4 times
  (`task_worker/workspace`, `2_strands_pydantic/workspace`, `3_maf_agno/workspace`,
  `4_mastra/workspace`). I read it once; all 4 match by md5. `maf_worker.py` and
  `agno_worker.py` were read as diffs against the Pydantic and Strands workers plus their
  differing tails. Together that covers every line.
- `6_mcp/memory/memory.txt` has 0 bytes (a placeholder that keeps the folder in git).
- **Jana files read to check claims:** `docs/BRIEF.md`, `docs/DECISIONS.md`,
  `docs/TECH_STACK.md`, `docs/PLAN_PRODUCTION_ARCHITECTURE.md`, `agent/structured.py`.
  Grepped: `backend/web.py` (routes, `public`, `snapshot`), `backend/core.py` (`Engine`,
  `Question`), `backend/events.py`, `backend/agent_service.py`, `web/vite.config.js`.

## 2. Per-file table

### 4_langchain_langgraph (12)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `1_lab1.ipynb` | LangChain's four layers of abstraction; Layer 1 building blocks: `ChatOpenAI`, `@tool`, a tool loop written by hand (cell 18), `with_structured_output` | INFO | This is the hand-written tool loop. It shows how little a loop needs, which supports the "no agent framework" decision. Jana's `agent/structured.py` already does structured output without LangChain. |
| `2_lab2.ipynb` | LangGraph: a state dict with an `add_messages` reducer, nodes and edges, `ToolNode` and `tools_condition`, `MemorySaver` and `SqliteSaver` checkpointers, time travel through `get_state_history`, LangSmith tracing | REJECT | A graph runtime around what Jana does as a single function call (DECISIONS: No agent framework). Checkpoint time travel is a weaker version of Jana's event log, which already replays from day one. LangSmith would send learner data to a third party. |
| `3_lab3.ipynb` | `create_agent` (Layer 3): tools, a checkpointer, `response_format`, `@wrap_tool_call` middleware, Playwright MCP through `MultiServerMCPClient` | REJECT | Jana has no tool loop. Structured output is `agent/structured.ask`. The middleware idea (code wrapped around each call) already exists as Jana's `ask_german` wrapper. |
| `4_lab4.ipynb` | Deep Agents: a todo tool, a filesystem backend, sub-agents with fresh context, Agent Skills (`SKILL.md`: only the name and description go into the prompt, the full file is read on demand). Says Deep Agents are "overkill for a quick question" | INFO | Background for Q6 (skills vs sub-agents). Jana's skills live in `.claude/skills/` for Claude Code (Stage 8), which is the same progressive-disclosure pattern. |
| `5_lab5.ipynb` | Sidekick built in three steps; `HumanInTheLoopMiddleware` with approve, edit and reject resumes through `Command(resume=...)`; the evaluator loop | INFO | Its argument, "we wrap it in our own loop rather than letting a framework run the show", supports Jana's decision. Human-in-the-loop exists in Jana as the learner override (`/api/override`). |
| `sidekick.py` | Evaluator-optimizer around a `create_agent` worker. `EvaluatorOutput` has `feedback`, `success_criteria_met` and `user_input_needed`. `MAX_ATTEMPTS = 3`. The tool calls made are passed to the evaluator as evidence. `TolerateToolErrors` turns a tool exception into a `ToolMessage`. `ModelCallLimitMiddleware(run_limit=30)`. `_advance` loops over interrupt, then evaluate, then accept, ask or retry | HAVE (loop) / ADAPT (two details) | Jana's `agent/structured.ask_german` is already this loop, with a **deterministic** evaluator (`lexicon.check`), which is stronger than an LLM judge. Two details worth taking: (a) a third exit, "needs the user", besides accept and retry, for the tutor or `explain.correct` when the input is ambiguous; (b) hand the evaluator evidence of what was done (Stage 6 judge prompt). |
| `sidekick_tools.py` | `McpSessions`: stdio MCP sessions kept open in one background asyncio task, because stdio must open and close in the same task. Off-the-shelf LangChain tools; `request_human_help` | REJECT | Jana makes no outbound MCP calls. Jana is the server in Stage 4, not a client. The fact about stdio needing one task is worth remembering if Jana ever tests its MCP server against a long-lived client. |
| `app.py` | Gradio front end for an agent: `gr.State` with `delete_callback` cleanup; a timer is the only writer of the live plan panel; an Approve button appears when the agent pauses | REJECT | Jana's front end is React. The point about one writer per panel and live progress next to a slow call does carry over (Q7, perceived latency). Jana already avoids the wait with the exercise bank. |
| `slide_kit.py` | python-pptx template wrapped as a tool, so the agent writes the words and code does the layout | INFO | The principle that the model writes content while code owns format matches Jana's schema plus template rendering. Nothing to adopt. |
| `styles.py` | Gradio theme, CSS and JS for the brand | INFO | Presentation only. Jana has `docs/BRAND.md`. |
| `sandbox/skills/fleet-slide/SKILL.md` | A skill file: frontmatter with name and description, then when to use it, house style and workflow | HAVE | `.claude/skills/*/SKILL.md` in Jana. |
| `sandbox/skills/fleet-slide/logo.png` | binary | INFO (skipped) | Image. |

### 5_agent_frameworks (54)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `1_google_adk_a2a/lab.ipynb` | The week's five steps (agent, run, tools, MCP, loop with a goal) in Google ADK; `InMemoryRunner.run_debug` vs `run_async`; A2A through `to_a2a` and `RemoteA2aAgent`. Says A2A's "hype runs well ahead of real adoption" | REJECT | Jana needs no agent runtime. The A2A verdict supports leaving it out of Jana. |
| `1_google_adk_a2a/SWAP_AI.md` | ADK reaches non-Gemini models through `LiteLlm(model=..., api_base=...)` | REJECT | DECISIONS rejects LiteLLM. `agent/models.py` already covers OpenAI-compatible endpoints. |
| `1_google_adk_a2a/a2a_demo/server.py` | `to_a2a(agent, port)` exposes an agent card plus JSON-RPC as an ASGI app | REJECT | Single learner, no agent-to-agent need. MCP is the brief's interface (Stage 4). |
| `1_google_adk_a2a/a2a_demo/spanish_concierge/__init__.py` | ADK package marker | INFO | — |
| `1_google_adk_a2a/a2a_demo/spanish_concierge/agent.py` | `RemoteA2aAgent` pointed at a known card URL; there is no discovery | REJECT | As above. |
| `1_google_adk_a2a/task_worker/__init__.py` | ADK package marker | INFO | — |
| `1_google_adk_a2a/task_worker/agent.py` | `LlmAgent` with three board tools plus the filesystem MCP server (`McpToolset`), scoped to `WORKSPACE` | INFO | The scoped filesystem server is least privilege enforced in code (Q9). Jana has no agent. |
| `1_google_adk_a2a/worker.py` | Seeds the board and runs the agent loop as a subprocess | INFO | — |
| `1_google_adk_a2a/quiet.py` | Silences library log noise before import | INFO | — |
| `*/board.py` ×4 (`1_google_adk_a2a`, `2_strands_pydantic`, `3_maf_agno`, `5_agent_loop`, identical by md5) | SQLite todo board: one table, WAL plus `busy_timeout=5000` so several processes can write; `reset_board` drops the table; status is updated in place | HAVE / REJECT | Jana's `db.connect()` already sets WAL. Updating status in place, with no history, is the pattern Jana's append-only `event` table exists to avoid. |
| `*/workspace/notes.txt` ×4 (identical by md5) | Demo input text ("building a small language tutor") | INFO | — |
| `2_strands_pydantic/SWAP_AI.md` | Strands `OpenAIModel(client_args={"base_url"})`; Pydantic AI `OpenAIChatModel` plus `OpenAIProvider(base_url)` | HAVE | The "one-line model swap through `base_url`" is how `agent/models.py` already reaches Ollama, DeepSeek and OpenRouter. |
| `2_strands_pydantic/strands_lab.ipynb` | Strands' five steps; a bare `Agent()` silently defaults to Bedrock; the model is "a swappable detail" | INFO | Supports keeping the model behind a protocol (`ModelClient`), which Jana has. |
| `2_strands_pydantic/strands_worker.py` | The same worker in Strands; `TASK_ID` and board-path arguments switch it between standalone and team mode | INFO | — |
| `2_strands_pydantic/pydantic_lab.ipynb` | Pydantic AI: typed `output_type`, `toolsets=[MCPToolset]`, Logfire in two lines | INFO | Jana gets typed output from Pydantic directly (`agent/schemas.py`, `structured.parse`). Logfire is hosted tracing: reject for learner data. |
| `2_strands_pydantic/pydantic_worker.py` | The same worker in Pydantic AI | INFO | — |
| `3_maf_agno/SWAP_AI.md` | MAF `OpenAIChatClient(base_url)`; Agno `OpenAILike` | HAVE | As above. |
| `3_maf_agno/maf_lab.ipynb` (skimmed) | Microsoft Agent Framework: `MCPStdioTool` subclassed to send stderr to DEVNULL; `WorkflowBuilder` for durable, checkpointed graphs | REJECT | No durable multi-step workflow in Jana. The event log is already the durable record. |
| `3_maf_agno/maf_worker.py` | The same worker in MAF | INFO | — |
| `3_maf_agno/agno_lab.ipynb` (skimmed) | Agno: microsecond agent creation; AgentOS (a FastAPI runtime) | REJECT | Jana already has FastAPI. Instantiation speed is irrelevant when Jana creates no agents. |
| `3_maf_agno/agno_worker.py` | The same worker in Agno; patches `agno_mcp.stdio_client` for stderr | INFO | — |
| `4_mastra/lab.md` | Mastra (TypeScript): `createTool` with zod, `MCPClient.listTools()`, Studio, built-in A2A | REJECT | Jana's model calls are Python by design (`agent/`). |
| `4_mastra/SWAP_AI.md` | `createOpenAI({baseURL})` | INFO | — |
| `4_mastra/env.ts` | Searches upward for the repo-root `.env` | INFO | Jana must never read `.env` in review. Nothing to adopt. |
| `4_mastra/package.json` | Pinned Mastra 1.42; `tsx` scripts | INFO | — |
| `4_mastra/package-lock.json` | lockfile | INFO (skipped) | — |
| `4_mastra/tsconfig.json` | strict TypeScript | HAVE | `web/tsconfig.json` is strict. |
| `4_mastra/scripts/dev.ts` | Loads the env, then spawns `mastra dev` | INFO | — |
| `4_mastra/src/mastra/index.ts` | Registers an agent for Studio; Studio's bundler cannot spawn `npx` | INFO | — |
| `4_mastra/step1.ts` … `step5.ts` (5 files, each read) | The five steps in TypeScript; `maxSteps: 25` bounds the loop | INFO | A step budget is a concept Jana keeps as `MAX_RETRIES`. |
| `4_mastra/tools.ts` | Board tools with zod schemas; filesystem MCP with `stderr: "ignore"` and `cwd` | INFO | — |
| `4_mastra/worker.ts` | Worker with `onStepFinish` logging each tool call | INFO | — |
| `4_mastra/board.ts` | The board in TypeScript over `node:sqlite` | INFO | — |
| `5_agent_loop/lab.md` | The capstone: an ADK orchestrator agent decides; its tools hold the "brittle, deterministic" mechanics; bounded repair (one fix per game) | ADAPT (principle) | "The agent owns the decisions; the tools own the mechanics" is the inverse of Jana's rule (code decides, the model only writes language). Keep Jana's rule. Take the bounding discipline. |
| `5_agent_loop/SWAP_AI.md` | Two-tier models (orchestrator vs worker), each set by an environment variable | HAVE | Jana's `agent_service` already routes authoring vs other tasks. |
| `5_agent_loop/agent_loop.py` | Entry point; after the agent finishes, a **deterministic final check** (`is_built`) reports what the agent missed | ADAPT | Every model-driven output gets an independent code check afterwards. Jana does this with `lexicon.check`, and should keep it for any future agentic path. |
| `5_agent_loop/config.py` | Model ids in one place, overridable by environment | HAVE | `backend/config.py`, `agent/models.py`. |
| `5_agent_loop/catalog.py` | A manifest of workers found by file existence; `shutil.which` for Windows `.cmd` shims | INFO | — |
| `5_agent_loop/orchestrator.py` | `make_tools(team)` closures over state the agent never sees; `_MAX_TURNS=80` through `RunConfig(max_llm_calls)`; `WORKER_TIMEOUT`, `QA_TIMEOUT`; one fix per game; `_ensure_site` template safety net; errors caught and the run winds up with what is built | ADAPT | The bounding pattern is the lesson: every model call has a call budget **and** a wall-clock budget, and a template fallback. Jana already has all three: the retry budget (`MAX_RETRIES`), the template fallback, and per-provider timeouts (`agent/models.py`, `timeout_s`, `REMOTE_TIMEOUT_S`). HAVE. |
| `5_agent_loop/prompts.py` | Goal-focused prompts kept apart from code; the game task tells workers to "invent your own content from what you know of the language" | ADAPT / conflict | Keeping prompts out of code: HAVE (`agent/instructions/*.md`). Unvalidated invented language content: **conflicts** with "never show unvalidated German". |
| `5_agent_loop/qa_agent.py` | A short-lived QA agent per game, using Playwright MCP, with `report_game` as the structured exit. **When the call budget runs out, the verdict defaults to `works: True`** | REJECT the default | A failed check counted as a pass is exactly a plausible-lie bug. In Jana a judge that cannot decide must report fail or unknown, never pass (Stage 6). |
| `5_agent_loop/css_agent.py` | One stateless agent turn; output checked by a crude test (`len > 40`), with a template on failure; `_strip_fences` | HAVE | `agent/structured.parse` (takes the outermost JSON object) plus template fallbacks in `generation.py`. |
| `5_agent_loop/live_board.py` | `rich.Live` view of the shared board, coloured per worker | INFO | — |
| `5_agent_loop/quiet.py` | Log silencing, plus muting ADK's duplicate call-limit tracebacks | INFO | — |

### 6_mcp (41)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `1_lab1.ipynb` | Using MCP servers from the OpenAI Agents SDK: `MCPServerStdio` (fetch, Playwright, filesystem scoped to `sandbox`); `list_tools` with `inputSchema`; remote `MCPServerStreamableHttp` (Context7) | INFO | Shows what an MCP client sees: tool name, description (from the docstring) and JSON schema (from the type hints). That is what Jana's Stage 4 tools must make clear. |
| `2_lab2.ipynb` | Write your own server (`backend.accounts_server`), list its tools, drive it with an agent; exercise: a push server | ADOPT | The direct template for Stage 4 (see section 3, learning 1). |
| `3_lab3.ipynb` | "Context engineering" with four MCP sources: knowledge-graph memory (`@modelcontextprotocol/server-memory`, `MEMORY_FILE_PATH`), Tavily web search restricted by `create_static_tool_filter`, agentic RAG over the Qdrant MCP server (the agent decides what to store), Massive market data with a local fallback | REJECT (memory, agentic RAG) / ADAPT (tool filter) | Memory the model writes for itself is unvalidated and outside the event log. Jana's memory is code-written (`memory.remember`). Agentic RAG puts storage under model control, the opposite of Jana's deterministic capture. Curating which tools are exposed carries over to the Stage 4 tool list. |
| `4_lab4.ipynb` | Capstone tour: 4 traders, each with a researcher agent wrapped as a tool (`as_tool`, the trader keeps control, unlike a handoff), 6 MCP servers, `LogTracer`, a scheduler loop. Note: "avoid the trap of assigning Agent responsibilities just because that's how human teams are organized" | INFO | Background for Q6 and Q8. The motivation for splitting agents is managing context, not the org chart. |
| `5_lab5.ipynb` | Observability through a custom trace processor; "self-improving" strategy through the `change_strategy` tool; production split into a FastAPI read-only API plus a Vite TypeScript front end with a dev proxy | HAVE (split) / REJECT (self-rewriting prompts) | Jana already has the split (`backend/web.py` serves the built app, `web/vite.config.js` proxies). An agent rewriting its own instructions skips eval-first: a prompt change must pass the evals. |
| `app.py` | Launches the Gradio dashboard | INFO | — |
| `backend/__init__.py` | Package docstring | INFO | — |
| `backend/accounts_server.py` | `FastMCP("accounts_server")`; five `@mcp.tool()` async functions with typed arguments and `Args:` docstrings, each **one line over the domain object** (`Account.get(name).…`); two templated resources `accounts://accounts_server/{name}`, `accounts://strategy/{name}`; `mcp.run(transport='stdio')` | ADOPT | Shape for `backend/mcp_server.py`. Do **not** copy the trusted `name` argument: any caller can act on any account. Jana has one learner, so there is no identity parameter. |
| `backend/accounts_client.py` | A client that reads a resource over stdio (`stdio_client` → `ClientSession.initialize` → `read_resource`); Windows/Jupyter stderr fix | ADAPT | Code, not the model, reads resources to build the prompt (`traders.run_agent`). For Jana, the shape of an end-to-end smoke test of the server. In-process tests are better for `npm run check`. |
| `backend/mcp_servers.py` | **Client-side** configs: `MCPServerStdio` parameters (`uv run -m backend.accounts_server`, `cwd`), `client_session_timeout_seconds=120`, a static tool filter, per-trader libsql memory (`mcp-memory-libsql`, `LIBSQL_URL=file:./memory/{name}.db`), a fallback server when there is no key | ADAPT | The launch command and `cwd` are what Claude Desktop's config needs for Jana (`uv run -m backend.mcp_server`). It does not construct a server (see section 4). |
| `backend/tracers.py` | `LogTracer(TracingProcessor)`: on trace and span start and end it writes a text line ("Started generation", plus name or server) to the SQLite `logs` table. The trader's name is smuggled inside the trace id (`make_trace_id`: `trace_<tag>0<random>`). No latency, tokens, cost or model fields | ADAPT | The idea (every agent step is written locally and shown in the UI) fits Jana. The mechanism does not: it needs the OpenAI Agents SDK, and it stores free text in a mutable log table. Jana should append a `model_call` **event** from `agent_service` with provider, model, latency, tokens, attempts and rejected words. |
| `backend/accounts.py` | Pydantic `Account` stored as one JSON blob, rewritten on every change; business rules raise `ValueError`; `report()` **writes** a time-series point as a side effect of a read | REJECT (persistence) | Rewriting state in place loses history. A read that writes breaks the derived-state contract. Jana's `event` plus `project.py` already does this better. |
| `backend/database.py` | `sqlite3` tables `accounts` (JSON upsert) and `logs`; tables created at import time | REJECT | Creating tables at import time is a hidden side effect. Jana's `db.connect()` and migrations are explicit. |
| `backend/market.py` | Tiered fallback through the provider's API (`price_methods`, remembers which tier worked), then the simulator when there is no key | INFO | The pattern (degrade to a boring correct thing) matches `generation.py`'s template fallback and the real-recordings-first policy. HAVE in spirit. |
| `backend/market_simulator.py` | Deterministic "random" prices from `sha256(ticker:n)` value noise: same input, same output | ADAPT (test idea) | Deterministic fakes keyed by input make tests reproducible. Jana's `agent/stub.py` plays this role. Worth the same hashing trick if a stub must vary its output by prompt. |
| `backend/market_server.py` | A one-tool FastMCP server over a pure function | ADOPT | The minimal Stage 4 starting point. |
| `backend/push_server.py` | FastMCP tool taking a Pydantic model as its argument (`PushModelArgs`); calls Pushover. It **`print`s inside a stdio server** | REJECT / caution | On stdio transport, stdout is the protocol channel, so a stray `print` risks corrupting it (medium confidence: depends on the SDK version). Jana's MCP server must log to stderr only. Push nudges also flirt with loss-aversion (intent). |
| `backend/reset.py` | Seeds the four traders' strategies | INFO | — |
| `backend/templates.py` | Instructions as Python f-strings with the date injected | HAVE (better) | Jana keeps instructions as `.md` files, identified by a hash of their text. |
| `backend/traders.py` | `get_model` routes by name to OpenRouter, DeepSeek, Grok or Gemini, all through `AsyncOpenAI(base_url)`; `researcher.as_tool`; `AsyncExitStack` over the MCP servers; resources read by code into the prompt; account JSON trimmed (`pop("portfolio_value_time_series")`) before prompting; `MAX_TURNS=30` | HAVE / ADAPT | DeepSeek through the OpenAI SDK base URL confirms Jana's adapter choice (DECISIONS). Trimming what code injects into a prompt is a cheap context-hygiene rule for `tutor.reply`. |
| `backend/trading_floor.py` | A scheduler loop with `asyncio.gather` over the traders; `USE_MANY_MODELS` puts four providers side by side | REJECT | A side-by-side demo is not a regression-tested comparison (Q1). Jana's Stage 7 report uses the eval harness. |
| `backend/api.py` | Thin, **read-only** FastAPI over the same store; the engine writes out of band; `require_trader` returns 404; log rows carry their display colour | HAVE | `backend/web.py`. Read-only GET endpoints next to a separate writer is the shape a `/api/telemetry` would take. |
| `demo/__init__.py` | Docstring | INFO | — |
| `demo/util.py` | Gradio CSS, forced dark theme, colour enum | INFO | — |
| `demo/ui.py` | Gradio dashboard reading the database in-process; a 0.5 s log timer, a 120 s data timer; returns `gr.update()` when nothing changed | REJECT | Jana is React. Rendering only when the data changed is generic. |
| `frontend/index.html` | Sidebar with a market-source badge, a **"Returns" ranking**, theme toggle | REJECT (ranking) | A leaderboard and ranking are ruled out by the intent. A "data source" badge is the honest-provenance idea Jana already shows (provenance per generation). |
| `frontend/package.json` | Vite 5, TypeScript, uPlot | INFO | — |
| `frontend/package-lock.json` | lockfile | INFO (skipped) | — |
| `frontend/tsconfig.json` | strict, `noUnused*` | HAVE | — |
| `frontend/vite.config.ts` | Dev proxy `/api` → `127.0.0.1:8000`, so there is one origin and no CORS | HAVE | `web/vite.config.js` does the same. |
| `frontend/src/api.ts` | Typed client mirroring the backend payload; one `get<T>` helper that throws on non-OK | HAVE | `web/src/lib/api.ts`. |
| `frontend/src/main.ts` | Two polling loops (data every 6 s, logs every 2 s); `markLeader` crowns the top trader | REJECT (leader) | Polling is fine for a monitor. The crowned leader is gamification. |
| `frontend/src/state.ts` | Client state seeded once, then a point appended per poll; capped at 5000 points | INFO | Jana's rule "server state is fetched, never mirrored" (TECH_STACK) is the stricter choice. |
| `frontend/src/panel.ts` | One component per trader; builds DOM with `textContent` (safe against injection) | INFO | — |
| `frontend/src/chart.ts` | Thin uPlot wrapper; sizes the chart after layout with a double requestAnimationFrame and a `ResizeObserver` | INFO | — |
| `frontend/src/heatmap.ts` | Tiles sized by value that flash on price ticks; ticker inserted through `innerHTML` (a model-chosen string) | INFO | A minor injection risk in the course. Jana should keep model text out of `innerHTML`. |
| `frontend/src/log.ts` | Activity log built with `textContent`, auto-scrolls | INFO | — |
| `frontend/src/theme.ts` | `data-theme` attribute plus localStorage | INFO | — |
| `frontend/src/transactions.ts` | Recent trades list | INFO | — |
| `frontend/src/styles.css` (skimmed) | Theme custom properties | INFO | — |
| `memory/memory.txt` | Empty placeholder (0 bytes) | INFO | — |

## 3. Top learnings (ranked by value to Jana)

1. **Stage 4 is a thin FastMCP adapter over code Jana already has.**
   - *Pattern:* `mcp = FastMCP("name")`. Each `@mcp.tool()` is a typed function whose
     docstring and `Args:` become what the model reads, and its body is one call into the
     domain layer. Read-only state goes in `@mcp.resource("scheme://.../{param}")`. The
     server runs with `mcp.run(transport="stdio")` and is launched as
     `uv run -m package.module` with `cwd` set to the project.
   - *Source:* `6_mcp/backend/accounts_server.py`, `market_server.py`, `push_server.py`;
     launch parameters in `mcp_servers.trader_mcp_servers`; `2_lab2.ipynb`.
   - *Where it goes:* a new `backend/mcp_server.py`. The full build is in section 3a below.
   - *Serves:* brief Stage 4 and the "agent-operable" engineering goal. Retrieval
     mechanism: Claude can quiz Mahi with Jana's own scheduler and grader.
   - *Cost:* the `mcp` dependency (one line in DECISIONS), ~100 lines, one test file.
2. **Resources are context code reads; tools are actions the model chooses.**
   - *Pattern:* the trader's code reads the account and strategy resources and puts them
     into the prompt (`traders.Trader.run_agent`, `accounts_client.read_*_resource`).
     Buying and selling are tools.
   - *Where it goes:* Jana exposes `jana://progress` and `jana://due-today` as resources,
     and `check_sentence` and `submit_answer` as tools. Never give the model a tool where
     code can supply the context.
   - *Cost:* none beyond learning 1.
3. **Bound every model-driven step, and wrap it in a deterministic safety net.**
   - *Pattern:* a call budget (`ModelCallLimitMiddleware(run_limit=30)`,
     `RunConfig(max_llm_calls=80)`, `maxSteps: 25`, `MAX_TURNS=30`), a wall-clock budget
     (`WORKER_TIMEOUT`, `QA_TIMEOUT`, `asyncio.wait_for`), bounded repair (one fix per game),
     a template fallback (`css_agent._template_*`, `orchestrator._ensure_site`) and an
     independent final code check (`agent_loop.main` → `is_built`).
   - *Status in Jana:* HAVE (`MAX_RETRIES`, provider timeouts, `generation` templates,
     `lexicon.check`). Keep it as the rule for any future agentic path.
   - *Serves:* the latency and "no unvalidated German" rules.
4. **A judge that cannot decide must not default to pass.**
   - *Pattern (the anti-example):* `qa_agent.judge_game` treats an exhausted call budget as
     `works: True`.
   - *Where it goes:* the Stage 6 judge and `evals/scoring.py` (Mahi's). A judge error,
     timeout or unparseable verdict scores as fail or unknown, is counted, and is never
     merged into pass.
   - *Serves:* Stage 6, and the plausible-lie class of bugs.
   - *Cost:* a test.
5. **Write each model call to a local log and show it.**
   - *Pattern:* `tracers.LogTracer` writes every trace and span to SQLite. `api.py` serves the
     last N rows. `frontend/src/log.ts` renders them, coloured by type.
   - *ADAPT for Jana:* `agent_service` appends a `model_call` event (provider, model,
     instruction hash, latency, input and output tokens, attempts, rejected words,
     outcome). `project.py` derives `model_stats`. A read-only `GET /api/telemetry` serves it.
   - *Serves:* Stage 7 (the local-vs-API latency and cost report) and Q7 (profile from
     traces before optimising).
   - *Cost:* a new event kind plus a projection test.
6. **Give the evaluator three exits and evidence.**
   - *Pattern:* `EvaluatorOutput` exits on accept, retry with feedback, or
     `user_input_needed`. The worker's tool calls are passed in as evidence of what was
     actually done (`Sidekick.evaluate`).
   - *ADAPT for Jana:* `ask_german` has accept, retry and give up. A "needs the learner"
     exit fits `explain.correct` when the sentence is ambiguous (two plausible intents): ask
     rather than guess. Stage 6: give the judge the case's `key_points` and the model's
     `rule_id` as evidence.
   - *Serves:* retrieval (the learner commits to one intended meaning).
   - *Cost:* a schema field plus eval cases (Mahi's).
7. **Curating the tool list is part of the design.**
   - *Pattern:* `create_static_tool_filter(allowed_tool_names=["tavily_search"])`
     (`mcp_servers.py`, `3_lab3`).
   - *For Jana:* Stage 4 exposes the brief's four tools. The plan's extra
     `set_model_mode`, `ask_jana` and `search_past_questions` each need a reason, because
     every tool is context the client model must read.
   - *Cost:* none.
8. **Split agents to manage context, not to mirror an org chart, and stay single until
   forced.**
   - *Source:* `6_mcp/4_lab4` (researcher as tool vs handoff; "avoid the trap…"),
     `4_lab4` (Deep Agents "overkill for a quick question"), `5_lab5` (Sidekick "drops back"
     to `create_agent`), `1_google_adk_a2a/lab` (A2A is hype).
   - *For Jana:* the record for keeping one call per task. Supports DECISIONS: No agent
     framework.
9. **Never let the model rewrite its own instructions; feed outcomes into evals.**
   - *Anti-pattern:* `change_strategy` plus "update your strategy to reflect those lessons"
     (`templates.py`, `5_lab5`).
   - *ADAPT for Jana:* real-world outcomes (learner overrides through `/api/override`, `OTHER`
     rule hits) become `"verified": false` eval candidates for Mahi. A prompt changes only
     through the evals.
   - *Serves:* Q1 and the Stage 8 regression gate.
10. **Deterministic fakes keyed by input.**
    - *Pattern:* `market_simulator.simulated_price` (sha256 of ticker and time) gives
      repeatable variation without a network.
    - *For Jana:* `agent/stub.py` already has this role. Use the hashing trick if MCP tool
      tests need varied but repeatable stub replies.
11. **The model is a swappable detail behind an OpenAI-compatible `base_url`.**
    - *Source:* every `SWAP_AI.md`; `traders.get_model` (DeepSeek at
      `https://api.deepseek.com/v1`).
    - *For Jana:* HAVE (`agent/models.py`). This confirms Phase 1's adapter choice with no
      LiteLLM.
12. **Skills load progressively.**
    - *Pattern:* only the name and description sit in the prompt; the body is read on demand
      (`4_lab4`, `SKILL.md`).
    - *For Jana:* HAVE in `.claude/skills/` (Stage 8). Keep each description sharp, because
      it is the only part that is always loaded.

### 3a. Stage 4 as this slice says to build it (`check_sentence`, `get_due_drills`, `submit_answer`, `get_progress`)

Following `accounts_server.py`, adjusted to Jana's invariants:

```python
# backend/mcp_server.py: shape only, a sketch (not run)
from mcp.server.fastmcp import FastMCP
from backend import (
    db,
    explain,
    core,
    web,
)  # web.public / stats_for, or move them to a shared module

mcp = FastMCP("jana")


@mcp.tool()
def check_sentence(sentence: str) -> dict:
    """Check a German sentence, correct it and name the rule it breaks.
    Args:
        sentence: one German sentence written by the learner
    """
    return explain.correct(sentence)  # same path as POST /api/correct


@mcp.tool()
def get_due_drills() -> dict:
    """Start or resume today's session and return the next drill, without its answer."""
    # Engine.open_session(conn) or Engine.start(conn); return session_id + web.public(question)


@mcp.tool()
def submit_answer(session_id: int, item_id: int, response: str) -> dict:
    """Grade the learner's answer to the current drill and return the next one.
    Args: ...
    """
    # Engine.resume(conn, session_id).submit(item_id, response); the deterministic grader decides


@mcp.tool()
def get_progress() -> dict:
    """Items due, attempts, and the forecast of recall on exam day."""
    # stats_for(conn)


@mcp.resource("jana://progress")  # the same data, for clients that attach context
def progress_resource() -> str: ...


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

What the slice teaches, and what Jana must add:

- **One line over the domain.** `accounts_server` tools are one-line calls into `Account`.
  Jana's equivalents already exist: `explain.correct`, `core.Engine.start`, `open_session`,
  `resume`, `submit` and `next_question`, and `web.stats_for`. The MCP layer must contain no
  SQL and no model calls of its own.
- **Connection per call.** `db.connect()` opens and closes inside each tool, like the
  per-request `Db` dependency in `web.py`. That keeps every tool call a short transaction
  on the event log.
- **Never send the answer.** Run the drill through `web.public()` (which drops `answer`).
  The client is a model: if the answer is in the payload, Claude can show it and the
  retrieval attempt is lost. This is the same invariant the browser has (desirable
  difficulty).
- **Code grades, not the client model.** `submit_answer` goes through `grader.py` inside
  `Engine.submit`. Claude relays, it does not judge. This is least privilege enforced in
  code (Q9).
- **No identity parameter.** `accounts_server` trusts a `name` argument. Jana has one
  learner, so no tool takes a learner id.
- **Errors come back as results.** `Account` raises `ValueError`, which FastMCP turns into
  a tool error. Jana should return `{"error": "nothing due"}` for expected states and let
  only real faults raise.
- **stdio hygiene.** Nothing may print to stdout. `push_server.py`'s `print` is the
  anti-example. Log to stderr or to the event log.
- **Launch.** Configure Claude Desktop like `mcp_servers.py`: command `uv`, args
  `["run", "-m", "backend.mcp_server"]`, cwd the repo. The first start is slow, so a
  generous client timeout (`client_session_timeout_seconds` 30 to 120 in the course).
- **Tests.** The slice only shows a subprocess client (`accounts_client.py`:
  `stdio_client` → `ClientSession` → `initialize` → `read_resource`). Use that for one
  smoke test. For `npm run check`, an in-process client session against `mcp` with the
  stub model is better, but that technique is **not in this slice**; check the MCP SDK
  docs.
- **Event logging.** Every MCP-originated attempt is already an `attempt` event through
  `Engine.submit`. Add `"via": "mcp"` to the payload so Stage 7 can separate channels.
- **Done when (brief):** Claude Desktop can quiz Mahi. Streamable HTTP and Lambda are not
  needed for that (see section 4).

### 3b. What this slice says about "no agent framework"

**For keeping the decision:**
- `5_lab5` and `sidekick.py`: "we wrap it in our own loop rather than letting a framework
  run the show". The evaluator-optimizer loop is plain Python around a worker.
- `4_lab4`: Deep Agents are "overkill for a quick question".
- `1_lab1` cell 18: the whole tool loop by hand is about ten lines.
- Week 5's thesis, "once you know one framework, you basically know them all…the agent is
  the agent": five frameworks wrap the same loop. Jana has no loop to wrap; every task is
  one structured call plus a retry, which `structured.ask_german` already is.
- `6_mcp/4_lab4`: the reason to split into agents is context management, not structure.
- `1_google_adk_a2a/lab`: A2A is hype.

**Against, or the revisit triggers:**
- The slice reaches for a framework only when there are tools, steps the model chooses,
  durable pauses for a human (`HumanInTheLoopMiddleware` + checkpointer + `Command(resume)`),
  or parallel workers (`5_agent_loop`). These are exactly DECISIONS' revisit triggers.
- None applies to Stages 4 to 8. In Stage 4 **Claude Desktop is the agent** and Jana is
  only a tool server. FastMCP is a protocol library, not an agent framework, so adding
  `mcp` does not touch the decision.
- **Correction to the brief's framing:** `5_agent_loop` is not a hand-written loop. Its
  `orchestrator.py` says the orchestrator "is not a Python loop…It is itself an ADK agent".
  The hand-written loops in this slice are `4_langchain_langgraph/1_lab1.ipynb` cell 18 and
  `Sidekick._advance`.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

| Plan claim (location) | Verdict | What the file actually says |
|---|---|---|
| §2 row: `4_langchain_langgraph/sidekick.py` (`Sidekick._advance`, `EvaluatorOutput`, `TolerateToolErrors`, `ModelCallLimitMiddleware`) is the source of a "Bounded Evaluator-Optimizer retry loop (`MAX_RETRIES = 2`)…with deterministic fallback when retries exhaust" | **Names CONFIRMED; details WRONG** | All four names exist. But sidekick uses `MAX_ATTEMPTS = 3`; `MAX_RETRIES = 2` is Jana's own constant in `agent/structured.py`. The evaluator is an **LLM** (`ChatOpenAI(...).with_structured_output(EvaluatorOutput)`), not a structured validation or syllabus check. When attempts run out it returns the last reply plus the evaluator's feedback, with **no deterministic fallback**. `TolerateToolErrors` and `ModelCallLimitMiddleware` are LangChain middleware for a **tool-using** agent and have no counterpart in Jana's tool-less calls. The loop the plan describes already exists in Jana (`ask_german` + `generation` templates), and it is stronger there (a deterministic evaluator). |
| §2 row: `6_mcp/backend/tracers.py` (`LogTracer`) → "log every model span (`model_call` telemetry) to SQLite/Postgres" | **Partly WRONG** | `LogTracer` is an OpenAI Agents SDK `TracingProcessor`. It writes **text lines** ("Started generation…") to a mutable `logs` table, keyed by a name hidden inside the trace id. It records **no latency, tokens, cost or model fields**, so it cannot feed Phase 4's `GET /api/telemetry` "latency, token usage, DeepSeek spend". Jana does not use the Agents SDK, so the class cannot be plugged in. The idea carries over; the implementation does not (learning 5). |
| §2 row and Phase 5: `6_mcp/backend/accounts_server.py` → "Thin `FastMCP` server with `@mcp.tool()` + `@mcp.resource()` over deterministic backend modules" | **CONFIRMED** | Exactly that: 5 tools and 2 templated resources, one line each over `Account`, `mcp.run(transport='stdio')`. |
| §2 row: `6_mcp/backend/mcp_servers.py` cited for the server | **WRONG (misattributed)** | It is **client** configuration: `MCPServerStdio` launch parameters for the trader's and researcher's servers, a tool filter, libsql memory. It constructs no server. Useful only for the Claude Desktop launch config. |
| §2 row: `6_mcp/3_lab3.ipynb` → "self-populated Agentic RAG Q&A memory" | **Partly CONFIRMED** | 3_lab3 Part 3 is agentic RAG: the **agent** decides what to store in the Qdrant MCP server. The plan's Phase 3 is the opposite: **code** captures every Q&A through hooks and the event log. Nothing in 3_lab3 supports ChromaDB, `bge-m3`, query rewriting or the event-sourced rebuild. The plan's design is defensible, but the citation describes a different mechanism. 3_lab3 also teaches knowledge-graph memory written by the model, which Jana should not adopt. |
| Phase 5: tools `check_sentence`, `get_due_drills`, `submit_answer`, `get_progress` "with one-line docstrings and strict typed inputs" plus read-only resources | **CONFIRMED** as the slice's pattern | `accounts_server` uses typed arguments and docstrings with an `Args:` block. Multi-line `Args:` docstrings are better than one-liners, because they are the argument descriptions the client model sees (`1_lab1` cells 7–8 show `description` and `inputSchema`). |
| Phase 5: extra tools `ask_jana`, `search_past_questions`, `set_model_mode` | **UNVERIFIABLE from slice; caution** | Nothing in the slice motivates them. `set_model_mode` lets an outside agent change runtime configuration: against least privilege (Q9) and against tool curation (`create_static_tool_filter`). Not in the brief's Stage 4 list. |
| Phase 5: "Runs over `stdio` locally (`uv run -m backend.mcp_server`)" | **CONFIRMED** | Matches `mcp_servers.py` (`uv run -m backend.accounts_server`, `cwd=PROJECT_DIR`). |
| Phase 5: "stateless streamable HTTP app (`stateless_http=True, json_response=True`…per-request server factory for Mangum)" | **UNVERIFIABLE in this slice** | The slice only *consumes* a remote streamable-HTTP server (`MCPServerStreamableHttp` to Context7 in `1_lab1`). It never serves one. The plan cites `undercover/` for this, which is another reviewer's slice. |
| Phase 5: "Automated MCP client tests exercise every tool and resource in-process" | **UNVERIFIABLE in this slice** | The slice has no tests. Its only client (`accounts_client.py`) spawns a subprocess over stdio. |
| Phase 4: "Pre-fetching RAG context in deterministic Python achieves the same personalization in a single structured LLM call" (rejecting autonomous tool loops) | **Supported** | `traders.run_agent` has code read the resources and inject them into the message rather than leaving it to the model. Bounded budgets everywhere. |
| Phase 4: "Unknown-rule capture… following `twin/tools.py`" | n/a | Not in this slice. |

**Where this slice argues for or against each of the six phases:**
- **Phase 1** (DeepSeek and local switching): *for* the adapter. `traders.get_model` reaches
  DeepSeek through `AsyncOpenAI(base_url="https://api.deepseek.com/v1")`, and every
  `SWAP_AI.md` does a one-line `base_url` swap with no LiteLLM. The slice says nothing on
  dropping Anthropic. Its `USE_MANY_MODELS` comparison is a live demo, not an eval: the
  bake-off belongs in `evals/`.
- **Phase 2** (ChromaDB + bge-m3): *nothing for it.* The only vector store in the slice is
  Qdrant reached over MCP (`3_lab3`), with no retrieval metrics. No evidence to overturn
  DECISIONS ("Embeddings in SQLite…revisit past about 100k vectors").
- **Phase 3** (live Q&A store): *mixed.* `3_lab3` shows memory written by the agent, which
  is the pattern to reject. The plan's event-first capture is better than the slice and
  matches Jana's invariant. Capture of every Q&A is not argued for anywhere in the slice.
- **Phase 4** (agentic RAG + evaluator + telemetry + RAG evals): the evaluator half is
  already HAVE (see above). Telemetry is *for* in spirit (`LogTracer` → API → UI) but needs
  Jana's own `model_call` event. The "agentic" label is a misnomer: the plan's retrieval is
  code-orchestrated, which the slice supports (resources read by code). Nothing on RAG
  metrics.
- **Phase 5** (MCP): *strongly for the stdio Stage-4 server.* The slice is the template.
  *Silent* on HTTP and Lambda serving.
- **Phase 6** (AWS): *nothing in this slice.* `6_mcp/5_lab5`'s production split is local
  FastAPI plus a Vite proxy, which Jana already has. It argues for nothing cloud-side.

## 5. Conflicts with Jana's recorded decisions or the brief's non-goals

| Course pattern | Conflicts with |
|---|---|
| `5_agent_loop/prompts.GAME_TASK`: workers "invent your own content from what you know of the language" for a language-learning arcade, with no validation; the QA check is only "does it load and respond" | intent: **never show unvalidated German**; content-generation rule (`lexicon.check` on every German string) |
| `5_agent_loop` games "keep a score", "sense of progression"; `6_mcp/frontend` "Returns" ranking and `markLeader` crown | intent: **no leaderboards**, no gamification; brief non-goal "Gamification beyond a simple streak" (the intent is stricter: no streaks either) |
| `qa_agent.judge_game`: call budget exhausted → `works: True` | plausible-lie rule; Stage 6 "judge only used once agreement is measured" |
| `Sidekick` evaluator, QA agent and `3_lab3` memory: LLM-judged success, uncalibrated | brief §2 "LLM only where it earns its place"; Stage 6 calibration requirement |
| `change_strategy` self-rewriting instructions (`templates.py`, `5_lab5`) | eval-first: a change to an instruction is not done until the evals have run (`.claude/rules/content-generation.md`) |
| `accounts.py` / `database.py`: state rewritten as a JSON blob; `report()` writes on read; tables created at import | invariant: `event` is append-only, `project.py` alone writes derived tables (DECISIONS: "The event log is the product") |
| Model-written memory (`server-memory` knowledge graph, `mcp-memory-libsql`, agentic Qdrant) | `memory.remember` is the one writer of embeddings (CODE_STANDARDS); event-sourced truth |
| LangSmith, Logfire, OpenAI hosted traces | single learner, local-first; learner data leaving the machine needs Mahi's yes |
| Frameworks (LangGraph, ADK, Strands, Pydantic AI, MAF, Agno, Mastra), LiteLLM through ADK | DECISIONS: **No agent framework**; OpenAI SDK rather than LiteLLM |
| Push notifications (Pushover) used as nudges | intent: no loss-aversion mechanics (a neutral "episode ready" would need its own justification) |
| Plan's `set_model_mode` MCP tool | least privilege (Q9); not in brief Stage 4 |
| A2A | brief: agent-operable means **CLI + MCP**, not A2A |

No conflict found with the brief's other non-goals (accounts, payments, mobile, speech,
CEFR beyond B1). The trading floor's multi-account design is irrelevant to Jana.

## 6. Engineering judgement

- **Q1 Model choice.**
  - *Slice:* the model is a one-line swap (`SWAP_AI.md` ×5, `traders.get_model`), and
    providers are compared side by side live (`trading_floor.USE_MANY_MODELS`, outcome =
    portfolio returns). There is no eval set, baseline or regression gate anywhere.
  - *Jana:* keep the swap cheap (HAVE), but a model change is accepted only through
    `evals run` against the committed baseline. Learner overrides feed `"verified": false`
    candidates (learning 9).
- **Q2 RAG vs fine-tuning.**
  - *Slice:* `6_mcp/3_lab3` frames all improvement as "context engineering" (memory,
    search, retrieval, integrations, tool curation). Nothing on fine-tuning.
  - *Jana:* context and prompting first. No fine-tune case has been made, and the 45/50
    baseline gives no reason for one.
- **Q3 Long context vs RAG.**
  - *Slice:* context is kept small rather than long. Deep Agents offload notes to files and
    give sub-agents fresh context (`4_lab4`). `traders.get_account_report` drops
    `portfolio_value_time_series` before prompting. Nothing on lost-in-the-middle or prompt
    caching.
  - *Jana:* trim what code injects (story history, due items) and compare with evals.
    Caching is not covered here.
- **Q4 Free-form testing.**
  - *Slice:* a code check first (`is_built`), then an LLM evaluator against success
    criteria with tool calls as evidence (`Sidekick.evaluate`, `qa_agent`). No human
    labels and **no judge calibration**, and an undecided judge counts as a pass.
  - *Jana:* keep the order (code → judge → Mahi), calibrate the Stage 6 judge against
    Mahi's 100 labels, and count judge failures as fail or unknown.
- **Q5 RAG debugging.** Nothing in this slice (the Qdrant lab has no retrieval metrics,
  filters or recall/precision).
- **Q6 Skills vs sub-agents.**
  - *Slice:* skills are progressive disclosure into shared context (`4_lab4`, `SKILL.md`).
    Sub-agents get isolated, fresh context (`create_deep_agent(subagents=…)`). Agent-as-tool
    keeps control, while a handoff passes the whole conversation (`6_mcp/4_lab4`). Model
    tiering appears in `5_agent_loop/config.py` (orchestrator vs worker, cheaper variants
    named).
  - *Jana:* skills for Claude Code (HAVE). No in-app sub-agents. Tiering is
    `agent_service`'s task routing.
- **Q7 Latency.**
  - *Slice:* perceived latency through live progress (`Sidekick.todos` plan panel on a 1 s
    timer; `live_board`), token streaming (`llm.stream`, `1_lab1`), hard timeouts
    (`WORKER_TIMEOUT`, `QA_TIMEOUT`), templates instead of waiting. No TTFT vs tokens/s
    profiling and no caching.
  - *Jana:* profile from `model_call` events first (learning 5). Stream only English or
    already-validated German: streaming German before `lexicon.check` would show
    unvalidated German. The exercise bank remains the main latency fix.
- **Q8 Single vs multi-agent.**
  - *Slice:* single by default ("Deep Agent would be overkill"; Sidekick "drops back" to
    one `create_agent`). Split only for context reasons ("avoid…human teams" note). When
    multi-agent is used it is orchestrator-worker over a shared board, not peer-to-peer.
    A2A is dismissed as hype.
  - *Jana:* single structured calls. No trigger has fired.
- **Q9 Security.**
  - *Slice, enforced in code:* the filesystem MCP server is scoped to one folder,
    `PIIMiddleware`, `HumanInTheLoopMiddleware` before side effects,
    `ModelCallLimitMiddleware`, static tool filters, `textContent` in the front end.
  - *Slice, enforced only in prompts:* "write files inside sandbox only"; "your account name
    is {name}", while `accounts_server` accepts any `name`. Also weak:
    `--allow-unrestricted-file-access`, an unauthenticated push tool, model text in
    `innerHTML` (heatmap).
  - *Jana Stage 4:* no identity argument; answers stripped by `web.public()`; grading only
    in `grader.py`; no config-changing tools; stdio local only. An API key in code if HTTP
    ever comes (Phase 6, `undercover`).
