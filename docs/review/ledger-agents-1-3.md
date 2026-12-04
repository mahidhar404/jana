# Ledger: agents/ weeks 1-3, guides, setup, root files (course files only)

Reviewer slice: `agents/1_foundations/`, `agents/2_openai/`, `agents/3_crewai/`, `agents/guides/`,
`agents/setup/`, and the root README/AGENTS files. Every `community_contributions/` folder is
excluded, per Mahi's update of 4 December.

STATUS: COMPLETE (4 December). Section order below: notes, 1 Coverage, 2 Per-file table, 3-6.

## Notes on the repo state (read before trusting any row)

- `agents/` working tree is not clean: `README.md`, `pyproject.toml`, `uv.lock` are **deleted**
  in the working tree and `1_foundations/1_lab1.ipynb` is **modified** (Mahi's own edit: it calls
  Gemini through Vertex AI's OpenAI-compatible endpoint). I read README.md and pyproject.toml via
  `git show HEAD:<path>`, and read both the working-tree and HEAD versions of `1_lab1.ipynb`.
  I changed nothing.
- There is **no root `AGENTS.md`** in `agents/` (neither on disk nor in `git ls-tree HEAD`).
  The six `AGENTS.md` files in `3_crewai/reference/*/` are one CrewAI-generated file, repeated.
- The refreshed (Summer 2026) week 1 no longer contains the old `Evaluation` Pydantic model and
  `rerun()` evaluator cell. In this slice the evaluator appears only as an exercise
  (`3_lab3.ipynb` cell 40, `4_lab4.ipynb` cell 23) and as the LLM-as-judge in `2_lab2.ipynb`.
  The structured judge + guard pattern is in `2_openai/3_lab3.ipynb` (`EmailReview`, `checker`).

## 1. Coverage

| | files in slice | read in full | duplicates (hash-confirmed, one copy read) | skimmed | skipped |
|---|---|---|---|---|---|
| root (`README.md`, `pyproject.toml`, `uv.lock`; no `AGENTS.md` exists) | 3 | 2 (at HEAD) | 0 | 0 | 1 (lockfile) |
| `1_foundations/` | 13 | 11 | 0 | 1 (`twin/styles.py`, CSS) | 1 (`twin/linkedin.pdf`, binary/personal) |
| `2_openai/` | 17 | 16 | 0 (`deep_research/messenger.py` was diffed: identical, counted as read) | 1 (`deep_research/styles.py`, CSS) | 0 |
| `3_crewai/` | 136 | 72 | 24 (`AGENTS.md` x5, `.gitignore` x5, `.python-version` x5, `user_preference.txt` x5, `custom_tool.py` x4) | 18 (3 generated reports, 15 generated `engineering_team/sandbox_*` design/app/backend/test/summary files) | 22 (12 empty `__init__.py`, `.gitkeep`, 9 `uv.lock`) |
| `guides/` | 12 | 12 | 0 | 0 | 0 |
| `setup/` | 5 | 4 (`SETUP-linux.md` via full diff vs mac) | 0 | 1 (`SETUP-PC.md`) | 0 |
| **Total** | **186** | **117** | **24** | **21** | **24** |

"Read in full" for `main.py` and crew `README.md` files: one read line by line, the other five
compared by full `diff` (differences are only names and inputs). Skimmed generated files were
judged by structure (headings, class/def lists, test counts, result lines), not line by line;
they are model output, not teaching material. Notebooks were read cell by cell through a
JSON-to-text script (`scratchpad/tools/nb.py`), outputs truncated to 600 characters; HTML
table boilerplate cells were filtered.

## 2. Per-file table

### Root of agents/

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `README.md` (deleted in working tree; read at HEAD) | Course intro; API costs; "cheaper alternatives like DeepSeek and free alternatives like using Ollama" | INFO | Course admin. Its cost note backs Jana's local-first default (`agent/models.py` `PROVIDERS["ollama"]`). |
| `pyproject.toml` (deleted in working tree; read at HEAD) | One env for 7 agent frameworks (openai-agents, crewai not here, langgraph, google-adk, pydantic-ai, strands, agno, agent-framework) | INFO | Shows the dependency weight of "learn every framework". Jana's `pyproject.toml` stays small; that is the point of the no-framework decision. |
| `uv.lock` (deleted in working tree) | Lockfile | INFO (skipped: lockfile) | Not read. |
| root `AGENTS.md` | Does not exist in `agents/` | n/a | Recorded so nobody looks for it. |

### 1_foundations/ (13 files)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `1_foundations/1_lab1.ipynb` | First chat call; chain question -> answer -> "is this answer correct?" second call (proto evaluator) | INFO | Working tree is Mahi's Vertex/Gemini edit; HEAD uses gpt-5.4-nano/mini/5.4. Nothing Jana lacks. |
| `1_foundations/2_lab2.ipynb` | One `OpenAI` client per provider via `base_url` (Anthropic, DeepSeek, Gemini, Groq, Grok, OpenRouter, Ollama); fan the same question to many models; LLM-as-judge ranks them with JSON-only output parsed by `json.loads` | HAVE (client) / ADAPT (judge) | Client pattern is `agent/models.py` `PROVIDERS` + `OpenAICompatible`. The judge here is unvalidated, uses a free-text "respond with JSON" prompt and a single judge; Jana's Stage 6 judge must use a schema and be calibrated against Mahi's labels (BRIEF §7 Stage 6). Note cell 13: `reasoning_effort="none"` is shown only on OpenAI `gpt-5.4-nano`, not on Ollama or DeepSeek. |
| `1_foundations/3_lab3.ipynb` | System prompt + history = "illusion of memory"; tool JSON schema; hand-written agent loop: `while finish_reason=="tool_calls"` | INFO / REJECT for now | Jana's tasks are one structured call (DECISIONS "No agent framework"). The loop is the 15-line answer if Jana ever needs tools: no framework required. The markdown says frameworks "shield" you from this `if`; the lab shows the `if` is small. |
| `1_foundations/4_lab4.ipynb` | Digital twin: `record_user_details`, `record_unknown_question` tools; dispatch first by `if`, then by `globals().get(tool_name)` ("for sure when we deploy, we will use this in a more protected way") | ADAPT (unknown-question capture) / REJECT (`globals()` dispatch) | The "never make up an answer; record what you couldn't answer" instruction maps to Jana's `OTHER` rule and draft-case capture, but in Jana it should be triggered by code (`rule_id == "OTHER"`, schema failure, lexicon rejection), not left to the model's choice to call a tool. `globals()` dispatch is a least-privilege anti-pattern; `twin/tools.py` fixes it with `tool_map`. |
| `1_foundations/5_extra.ipynb` | Visible agent loop with checklist tools (`create_checklist`, `mark_complete`) and a rich TUI, Claude Code style | INFO | Teaches planning-as-tool. No Jana task needs a model-chosen multi-step plan; Jana's "plan" is FSRS + `scheduler.py`, which is deterministic by design (intent: "The app decides what to study"). |
| `1_foundations/RENDER_INSTRUCTIONS.md` | Deploy the twin free on Render; secrets in dashboard env vars; free tier sleeps after 15 min | INFO | Single-learner local app; not a deploy target. Cold start of 30-60 s would be a latency/pedagogy bug anyway. |
| `1_foundations/twin/app.py` | The twin as a module: `chat()` with the tool loop, Gradio `ChatInterface` | INFO | Same loop as lab 4. Note: no loop cap (unbounded `while`), no error handling. |
| `1_foundations/twin/context.py` | Builds `TWIN_SYSTEM_PROMPT` once at import from PDF + summary (static prefix) | HAVE | Jana renders `agent/instructions/*.md` with `string.Template` and hashes them (`agent/instructions.py`). A static prefix like this is the cacheable part (see Q3/Q7). |
| `1_foundations/twin/tools.py` | `record_user_details`, `record_unknown_question` push to phone via Pushover; JSON tool schemas; `tool_map` allowlist dispatch with "Unknown tool" fallback | ADAPT | `record_unknown_question` only sends a push notification: no storage, no review flag. The plan's use (draft eval candidates with `"verified": false`) is an adaptation, not what the file does. `tool_map` allowlist is the right pattern if Jana's MCP server (Stage 4) dispatches by name. |
| `1_foundations/twin/styles.py` | Gradio CSS/JS theme (skimmed: 12 KB of CSS) | INFO | Jana's web app has its own brand (`docs/BRAND.md`). |
| `1_foundations/twin/summary.txt` | Ed's two-line bio (context data) | INFO | Data. |
| `1_foundations/twin/requirements.txt` | 5 deps for Render | INFO | |
| `1_foundations/twin/linkedin.pdf` | Ed's LinkedIn PDF | INFO (skipped: binary, personal data) | Not opened. |

### 2_openai/ (17 files)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `2_openai/1_lab1.ipynb` | OpenAI Agents SDK: `Agent`, `Runner.run`, `trace()`, streaming, `@function_tool`, `SQLiteSession` memory | ADAPT (tracing idea) / REJECT (SDK) | `trace()` sends spans to platform.openai.com: useless for Ollama and a privacy leak for a learner's German. Jana should log its own span per call (see Top learning 2). `SQLiteSession` duplicates what Jana's event log already does better. |
| `2_openai/2_lab2.ipynb` | Orchestration "by code: more predictable and deterministic" vs "by LLMs: more powerful"; parallel `asyncio.gather` of 3 writers + picker; agents-as-tools; handoffs ("I am not a fan of handoffs. They seem very unreliable"); `tool_choice="required"` | ADOPT (principle) | The clearest course statement backing Jana's code orchestration. Ed also says he "needed to force the tool use otherwise this didn't work" for handoffs. Parallel generate-then-pick is a candidate for exercise-bank prefetch (generate N, keep the one that passes `lexicon.check` and a cheap judge), offline only. |
| `2_openai/3_lab3.ipynb` | Non-OpenAI models via `AsyncOpenAI` + `OpenAIChatCompletionsModel`; structured outputs with Pydantic `Field(description=...)` ("Not all providers support Structured Outputs"); output guardrail with `@output_guardrail` + tripwire; "framework voodoo"; the same check done "simpler" as a separate call + `if`; gotcha: input guardrails run only on the first agent, output only on the last; optional Sandbox Agents and an MCP teaser (Context7) | HAVE (structured + explicit guard) | Jana already does structured output per schema (`agent/schemas.py`) and an explicit post-generation check (`agent/structured.py` `ask_german` + `lexicon.check`). The lab confirms the explicit form is what Ed prefers. The gotcha is a concrete reason not to rely on framework guardrails. The Context7 MCP cell calls a remote server: untrusted tool output flows into the model, no validation (Q9). |
| `2_openai/4_lab4.ipynb` | Deep research "the bulletproof way": orchestrate with code, separate `Runner.run()` per step, structured outputs at each point; hosted tools are "costly and lock you in" | ADOPT (principle) / REJECT (hosted tools) | Supports the plan's "code-orchestrated pipeline". Hosted `WebSearchTool` is irrelevant: Jana has no web search and must not show unvalidated German. |
| `2_openai/code/orders.py` | Deliberately buggy fixture for the Sandbox Agent: `dict.fromkeys(ids, [])` shares one list across keys | INFO | A good "break it on purpose" example (BRIEF §8.5): the bug is plausible, passes a glance, and silently corrupts output. |
| `2_openai/messenger.py` | SMTP email + Pushover push helpers | REJECT | No outbound messaging in Jana; single learner, local app. |
| `2_openai/deep_research/README.md` | HF Spaces front-matter | INFO | |
| `2_openai/deep_research/app.py` | Gradio Blocks UI streaming status lines from an async generator | ADAPT | Streaming progress to the UI ("Searching...", "Writing...") is a perceived-latency tool (Q7). Jana's slow paths (story generation, Schreiben grading) could stream status or tokens; most of Jana's latency is already removed by the exercise bank. |
| `2_openai/deep_research/research_manager.py` | `ResearchManager.run` is an async generator: `gen_trace_id`, `trace()`, then plan -> `asyncio.gather` searches -> write -> email, one `Runner.run` per step, yields status; no handoffs, no guardrails, no error handling (one failed search fails `gather`), no retry | ADOPT (shape) | The plan's citation holds: this is code orchestration, not handoffs. But it still uses the Agents SDK (`Runner`, `Agent`) for each step, so it is not an argument for "no framework" in itself; it is an argument that the framework adds little when code drives. Jana's `generation.py` / `agent_service.py` already have the shape; what Jana lacks is the per-run trace id. Do not copy the missing error handling: Jana's adapters return failures as `Generation.error` (`agent/models.py`). |
| `2_openai/deep_research/planner_agent.py` | `WebSearchPlan`/`WebSearchItem` with `reason` + `query` fields; count from env | INFO | "Reason before value" field ordering is a cheap prompt trick; Jana's correction schema could put `explanation` before `correction`, but that changes Mahi's schema (BRIEF §3.5): Mahi's call. |
| `2_openai/deep_research/search_agent.py` | Hosted `WebSearchTool`, `tool_choice="required"` | REJECT | No web search in Jana. |
| `2_openai/deep_research/writer_agent.py` | `ReportData` schema (`short_summary`, `markdown_report`, `follow_up_questions`) | INFO | |
| `2_openai/deep_research/email_agent.py` | `send_email_tool`, `tool_choice="required"`, env flag to fall back to push | REJECT | No outbound messaging. |
| `2_openai/deep_research/messenger.py` | Identical to `2_openai/messenger.py` (diffed) | REJECT (duplicate) | |
| `2_openai/deep_research/simple.py` | Minimal Gradio wrapper over `ResearchManager` | INFO | |
| `2_openai/deep_research/styles.py` | Gradio CSS/JS, examples (skimmed) | INFO | |
| `2_openai/deep_research/requirements.txt` | 6 deps | INFO | |

### 3_crewai/ (136 files)

Grouping: the six crews (`coder`, `debate`, `engineering_team`, `financial_researcher`,
`researcher`, `stock_picker`) are `crewai create crew` scaffolds. Byte-identical files were
confirmed by `md5`; near-identical files (README, main.py) by `diff`.

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `3_crewai/README.md` | Install CrewAI 1.14.4 pinned ("CrewAI does sometimes make breaking changes"); reference vs coursework folders; Docker needed for the coding crews | INFO | The pin warning is a cost of frameworks Jana avoids. |
| `3_crewai/coursework/.gitkeep` | Empty placeholder | INFO (skipped: empty) | |
| `3_crewai/reference/*/AGENTS.md` (6 files, identical md5; read once in full) | CrewAI's auto-generated guide for coding assistants: YAML agents/tasks, `@CrewBase`, Flows (`@start/@listen/@router`, `@persist`, `@human_feedback`), task `guardrail` + `guardrail_max_retries` (default 3), memory (ChromaDB short-term + SQLite long-term), `crewai test`, deploy to AMP | INFO / ADAPT (one idea) | Jana's Stage 8 already has its own `AGENTS.md`/`CLAUDE.md` + skills, a better form of the same "teach the coding agent the house patterns" idea (HAVE: `.claude/skills/`, `AGENTS.md`). Task guardrail with bounded retries = Jana's `ask_german` `MAX_RETRIES = 2` (HAVE). The file's `@tool` calculator example uses `eval(expression)`: a security anti-pattern. |
| `3_crewai/reference/*/.gitignore`, `*/.python-version`, `*/knowledge/user_preference.txt`, `*/src/*/__init__.py`, `*/src/*/tools/__init__.py` (36 files, 6 identical copies each; one of each read) | Scaffold boilerplate; `user_preference.txt` is a fake "John Doe" knowledge file; `__init__.py` empty | INFO (duplicates) | |
| `3_crewai/reference/{coder,debate,engineering_team,financial_researcher,researcher}/src/*/tools/custom_tool.py` (5 identical) | `BaseTool` template that returns a placeholder string | INFO (duplicates) | |
| `3_crewai/reference/*/README.md` (6, differ only by crew name; one read in full, rest diffed) | Scaffold README ("will create a `report.md`" even where false) | INFO (duplicates) | |
| `3_crewai/reference/*/pyproject.toml` (6; all read) | `crewai[tools]==1.14.4`, script entry points `run/train/replay/test/run_with_trigger`; `engineering_team` adds gradio + a uv workspace member | INFO | |
| `3_crewai/reference/*/src/*/main.py` (6; `debate` read in full, the rest diffed against it) | `run()` with inputs dict + `train`/`replay`/`test` wrappers that re-raise as bare `Exception` | INFO | `crewai test -n 5 -m gpt-4o` uses an LLM to score the crew: an uncalibrated judge, the opposite of BRIEF Stage 6. |
| `3_crewai/reference/*/uv.lock` (9 lockfiles, ~0.7 MB each, 3 identical in `engineering_team/sandbox_*`) | Lockfiles | INFO (skipped: lockfile) | Not read. |
| `debate/src/debate/config/agents.yaml`, `tasks.yaml` | One `debater` agent used for both propose and oppose; a `judge` "based purely on the arguments presented" | ADAPT (judge prompt idea) | The "judge only on what is presented, not your own views" framing is worth copying into Jana's Stage 6 judge instruction (grade the explanation against `key_points`, not the judge's own grammar). |
| `debate/src/debate/crew.py` | Sequential crew; `tracing=True` | INFO | |
| `debate/output/propose.md`, `oppose.md`, `decide.md` | Generated debate outputs (read) | INFO | Same model writes both sides and judges: self-preference risk BRIEF Stage 6 asks Jana to test for. |
| `researcher/src/researcher/config/agents.yaml`, `tasks.yaml`, `crew.py` | Two-agent sequential research -> report; `{topic}`/`{current_year}` interpolation | INFO | |
| `researcher/report.md` | Generated 25 KB LLM-trends report (skimmed: first 20 lines) | INFO (skimmed: generated) | Unverified model output; nothing to learn from its content. |
| `financial_researcher/src/financial_researcher/config/agents.yaml`, `tasks.yaml`, `crew.py` | Researcher with `SerperDevTool` + analyst; `context: [research_task]`; "should not be used for trading decisions" put in the prompt | INFO | A disclaimer in a prompt is not a control. |
| `financial_researcher/output/report.md` | Generated 25 KB Apple report (skimmed: first 30 lines) | INFO (skimmed: generated) | |
| `stock_picker/src/stock_picker/config/agents.yaml`, `tasks.yaml` | Hierarchical crew with a manager agent; "Don't pick the same company twice" left to agent memory | REJECT | Hierarchical, model-chosen delegation is the least predictable orchestration; Jana's scheduler decides, deterministically. "Don't repeat" as a prompt rule is the kind of rule Jana enforces in code (e.g. the bank's dedup, FSRS). |
| `stock_picker/src/stock_picker/crew.py` | `output_pydantic` per task (`TrendingCompanyList`, `TrendingCompanyResearchList`); `Process.hierarchical`, `manager_agent`, `memory=True` | HAVE (schemas) / REJECT (hierarchy, memory) | Schema between steps = Jana's `agent/schemas.py`. CrewAI memory uses ChromaDB + its own SQLite, a second store Jana's DECISIONS rejects. |
| `stock_picker/src/stock_picker/tools/push_tool.py` | `@tool` push notification | REJECT | No outbound messaging. |
| `stock_picker/output/trending_companies.json`, `research_report.json` (skimmed first 1.5 KB), `decision.md` | Generated outputs | INFO | |
| `coder/src/coder/config/agents.yaml`, `tasks.yaml`, `crew.py` | One agent with sandbox tools writes and runs code | INFO | |
| `coder/src/coder/tools/sandbox_tools.py` | File tools scoped to `SANDBOX_DIR`; code runs in `docker run --rm` with 60 s timeout; tool caching turned off because state changes (`_never_cache`) | ADAPT (Q9) | Isolation of untrusted execution in a container is the right idea, but `SANDBOX_DIR / filename` has no path-traversal check (`../`), and the container has network access. If Jana's MCP server ever takes a file or path argument, validate it in code. The "don't cache tools whose state changes" note is a real bug class. |
| `coder/output/code_and_output.txt` | An earlier run where the model said it could not execute code and gave "expected" output | INFO | Honest-refusal example: the model did not fake execution. Contrast with plausible-lie bugs (memory note). |
| `coder/output/solution.md`, `coder/sandbox/solution.py` | Generated solution and its file | INFO | |
| `engineering_team/src/engineering_team/config/agents.yaml`, `tasks.yaml` | Lead on `gpt-5.5` designs, three engineers on `gpt-5.4-mini` build; Context7 MCP only for lead and frontend; tasks pass `context` explicitly; "keep working until all unit tests pass" | ADAPT (model tiering) | Model tiering by task difficulty is the same idea as Jana's authoring vs local client (`agent/models.py` `authoring_client`, `local_client`). Already HAVE in spirit. |
| `engineering_team/src/engineering_team/crew.py` | Sequential crew; `mcps=[...]` per agent | INFO | |
| `engineering_team/src/engineering_team/main.py` | Requirements as a string; `reset_sandbox()` before kickoff; imports `patch` for its side effect | INFO | |
| `engineering_team/src/engineering_team/patch.py` | Monkey-patch for a CrewAI 1.14.4 bug: MCP tool names with hyphens unreachable ("Re-verify on crewai upgrade") | INFO (argues for Jana's decision) | Concrete cost of a framework: Ed had to patch private internals (`MCPToolResolver._resolve_external`) to make MCP work. Strong evidence for "no agent framework". |
| `engineering_team/src/engineering_team/tools/sandbox_tools.py` | As coder's, plus `reset_sandbox()` (`uv init` + `uv add gradio`) and a 300 s timeout | ADAPT (Q9) | Same comments as coder's sandbox tools. |
| `engineering_team/README.md`, `pyproject.toml` | Scaffold | INFO | |
| `engineering_team/sandbox_{claude,gpt,mixed}/design.md`, `app.py`, `backend.py` / `account_backend.py`, `test_backend.py` / `test_account_backend.py`, `test_summary.md` (15 generated files, 15-36 KB each; skimmed: headings, class/def lists, test counts, result tails) | The same crew run with three model mixes; outputs compared (33, 32, 49 unit tests, all "OK") | INFO (skimmed: generated) | A model bake-off on one task, judged only by self-written tests that the same agents wrote. Note `sandbox_mixed` uses `float` for money where the others use `Decimal`: passing tests did not catch a design flaw. Lesson for Jana: green self-tests are not an eval (Q1, Q4). |
| `engineering_team/sandbox_*/_validate.py`, `_run_tests.py`, `run_tests.py`, `run_all.py`, `check_*.py`, `debug_run.py`, `import_test.py`, `hello.py`, `share_prices.py`, `pyproject.toml` (17 small generated files; all read) | Agent-written smoke and debug scripts | INFO | The pile of `debug_run.py` / `import_test.py` in `sandbox_gpt` shows an agent flailing; it is what an unbounded "keep working until tests pass" loop leaves behind. |

### guides/ (12 files)

Most guides link out to chatgpt.com shares; those links were not followed (no network).

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `guides/01_intro.ipynb` | Table of contents | INFO | |
| `guides/02_command_line.ipynb` | Links to shell briefings | INFO | |
| `guides/03_git_and_github.ipynb` | Pull and PR etiquette: clear notebook outputs, under 2,000 lines, "don't include ... LLM artifacts" | INFO | |
| `guides/04_technical_foundations.ipynb` | ChatGPT vs API; `.env`; networking; client libraries | INFO | Jana already keeps keys in `.env`, never read (AGENTS.md). |
| `guides/05_notebooks.ipynb` | Notebooks as a scientist's tool; kernel state; `tqdm` | INFO | |
| `guides/06_python_foundations.ipynb` | Python basics, NameErrors | INFO | |
| `guides/07_vibe_coding_and_debugging.ipynb` | Put the date in prompts; ask for short code; ask several LLMs and pick; have a second LLM verify; avoid 100-200-line generations; small testable steps with tests | HAVE | Jana's `docs/PROCESS.md` and BRIEF §8.2 ("small steps", "no file over ~300 lines") say the same. |
| `guides/08_debugging.ipynb` | Reproduce in 5-10 lines; simplify; then ask | INFO | Fits BRIEF §8.5 "break it on purpose". |
| `guides/09_ai_apis_and_ollama.ipynb` | The `openai` library is "just a utility for making HTTP calls"; OpenAI-compatible base URLs for Anthropic, DeepSeek (`https://api.deepseek.com/v1`), Gemini, Grok, Groq, OpenRouter, Ollama (`http://localhost:11434/v1`, any api_key); cost warnings ("risk of Agents getting into a loop"); "smaller models struggle with the more advanced projects"; "Chat models often do better than Reasoning models because Reasoning models can 'over-think'... It's important to experiment"; how each framework swaps providers | HAVE | Jana's `agent/models.py` `PROVIDERS` is exactly this (Ollama + DeepSeek + OpenRouter through `OpenAICompatible`). **The notebook never mentions `reasoning_effort`** (grep-verified). Its reasoning advice is general ("experiment"); Jana's reasoning-off setting comes from Jana's own measurement (DECISIONS "Ollama with reasoning off", 2.6 s broken vs 0.3 s valid). |
| `guides/10_intermediate_python.ipynb` | Comprehensions, generators (streaming), Pydantic, decorators, Docker one-liner | INFO | |
| `guides/11_async_python.ipynb` | `async`/`await`, forgetting `await`, `asyncio.gather` for parallel waits | INFO | Relevant only if Jana's prefetch ever parallelises model calls; Ollama on one laptop serialises anyway. |
| `guides/12_starting_your_project.ipynb` | "Be a Scientist": first ask how you will evaluate success, what data you have; "Agents, RAG or fine-tuning? ... You should do all of the above ... (a) come up with an evaluation criteria, (b) develop a curated dataset, (c) test different ideas"; "my instinct is often wrong"; start small, perfect each LLM call | HAVE (principle) | This is the course's own statement of Jana's eval-first brief (BRIEF §1 "The differentiator ... is the evaluation suite"). It argues against the plan's habit of adopting machinery (ChromaDB, bge-m3, reranking) before an eval shows the need. |

### setup/ (5 files)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `setup/SETUP-mac.md` | Cursor, clone, `uv sync`, OpenAI key optional ("Set a fixed budget ... disable the automatic recharge"), `.env` in repo root | INFO | Budget advice is relevant to Phase 1 (DeepSeek spend): keep the paid-run confirmation already in the plan. |
| `setup/SETUP-linux.md` | Same as mac plus git/FUSE notes (read via full `diff` against mac) | INFO | |
| `setup/SETUP-PC.md` | Same plus Windows gotchas (260-char paths, Build Tools) (skimmed: headings and gotcha lines) | INFO | |
| `setup/SETUP-node.md` | Node 22+ for weeks 4 and 6 | INFO | Jana uses Node 24 already. |
| `setup/troubleshooting.ipynb` | Environment checks; `.env` key checks; prints the key in full ("press Clear All Outputs"); SSL workaround `httpx.Client(verify=False)` "isn't OK for production code" | INFO / REJECT (patterns) | Printing a key and disabling TLS verification are lab-only shortcuts. Jana must never adopt either (AGENTS.md: never print `.env`). |

## 3. Top learnings (ranked by value to Jana)

1. **Write the course's own evidence into the "No agent framework" decision.**
   Pattern: orchestrate by code; treat guardrails as explicit checks; distrust handoffs. Ed says
   orchestration "by code: more predictable and deterministic" (`2_openai/2_lab2.ipynb` cell 16),
   "I am not a fan of handoffs. They seem very unreliable" (cell 42), calls SDK guardrails
   "framework voodoo" and shows the same check as a separate call plus an `if`
   (`2_openai/3_lab3.ipynb` cells 27, 33-35, plus the gotcha that input/output guardrails run only
   on the first/last agent), builds deep research "the bulletproof way" with one `Runner.run()` per
   step (`2_openai/4_lab4.ipynb` cell 5; `deep_research/research_manager.py` `ResearchManager.run`),
   and had to monkey-patch CrewAI's private MCP resolver to make it work
   (`3_crewai/reference/engineering_team/src/engineering_team/patch.py`, `_resolve_external`),
   while pinning CrewAI because it "does sometimes make breaking changes" (`3_crewai/README.md`).
   The hand-written tool loop is 15 lines (`1_foundations/3_lab3.ipynb` cell 37).
   Where: `docs/DECISIONS.md` "No agent framework", Alternatives/Revisit. Serves: Stage 8 (a
   decision an interviewer will probe). Cost: one paragraph.

2. **One trace id per learner action, one recorded span per model call, kept locally.**
   Pattern: `gen_trace_id()` + `with trace(...)` around a multi-step run, status yielded with the
   trace link (`research_manager.py`); `trace()` in every Agents SDK lab; `tracing=True` on every
   crew. The course sends traces to platform.openai.com; Jana must keep them local (Ollama has no
   such dashboard, and the learner's German is private).
   Where: `backend/agent_service.py` already sees every `Generation` (which carries `provider`,
   `model`, `latency_ms`, tokens, `error`); record it with a trace id, the instruction hash and the
   retry count. Whether it goes in `event` (plan) or a separate append-only telemetry table is an
   architecture-reviewer call: telemetry in the learner's event log bloats replay. Serves: Stage 7
   (latency/cost numbers from real use), Q4 error analysis, Q7 profiling. Cost: small; one table,
   one write per call.

3. **Capture what the model could not handle, but trigger the capture in code.**
   Pattern: `record_unknown_question` (`1_foundations/twin/tools.py`, `4_lab4.ipynb` cells 7, 9,
   17: "If you don't know the answer, use your tool to record the question ... Never make up an
   answer"). In the course this is a model-chosen tool that only pushes a phone notification.
   Where: `backend/agent_service.py` writes a draft candidate (`"verified": false`, never into
   `evals/cases/`) when a correction returns `rule_id == "OTHER"`, when `ask_german` exhausts
   `MAX_RETRIES`, or when the learner overrides a grade (DECISIONS key §7 already names overrides
   as an eval set). Mahi reviews and promotes. Serves: Q1 (production failures into the eval set),
   Stage 1 growth to 50 cases, "never show unvalidated German". Cost: small.

4. **Explicit post-generation checks beat framework guardrails; Jana already has the right one.**
   Pattern: `EmailReview` structured checker + plain `if` (`2_openai/3_lab3.ipynb`). HAVE:
   `agent/structured.py` `ask_german` with `lexicon.check` and retry-with-feedback. Keep it the only
   gate; do not add a second, framework-level one. Serves: "never show unvalidated German".
   Cost: none.

5. **An LLM judge is shown everywhere in this slice and calibrated nowhere.**
   Pattern: judge ranks 6+ models from one answer each (`1_foundations/2_lab2.ipynb` cells 31-36);
   `judge` agent "based purely on the arguments presented" (`3_crewai/reference/debate/.../agents.yaml`);
   `crewai test` scores crews with an LLM (`*/main.py` `test()`); one model writes both debate sides
   and judges them. Where: BRIEF Stage 6 already requires agreement with Mahi's labels and bias
   tests; borrow only the "judge on what is presented, not your own view" framing for the judge
   instruction, and use a schema, not "respond with JSON". Cost: nothing new.

6. **Allowlist tool dispatch and validate arguments in code (for the Stage 4 MCP server).**
   Pattern: `tool_map` with an "Unknown tool" fallback (`twin/tools.py` `handle_tool_calls`) versus
   `globals().get(tool_name)` (`4_lab4.ipynb` cell 15, which Ed flags as unsafe for deployment).
   Counter-example: `sandbox_tools.py` joins `SANDBOX_DIR / filename` with no traversal check.
   Where: `backend/mcp_server.py` (Stage 4): explicit tool list, Pydantic arguments, ids checked
   against the DB, never return a drill's answer before submission. Serves: Stage 4, Q9.
   Cost: built in from the start.

7. **Generate several, filter deterministically, then pick: offline only.**
   Pattern: three writers in parallel with `asyncio.gather`, then a picker
   (`2_openai/2_lab2.ipynb` cells 21-23). Where: `backend/prefetch.py` / `bank.py`: generate N
   candidates overnight, drop those that fail `lexicon.check` and the grader's answer-key checks,
   keep the best by a cheap check. Serves: desirable difficulty with validated German; latency is
   already removed by the bank. Cost: N times the tokens, offline on Ollama: free but slow.
   Measure first that first-try failure rates justify it.

8. **Stream progress on the slow paths.**
   Pattern: `ResearchManager.run` is an async generator that yields status lines into Gradio
   (`deep_research/app.py`); `Runner.run_streamed` (`2_openai/1_lab1.ipynb` cell 12). Where: story
   episode generation and Schreiben/Sprechen grading in `backend/web.py` (Jana has no streaming
   today). Serves: intent "Latency is a pedagogy bug"; perceived latency only. Cost: medium
   (SSE route + React reader); do it only after trace data (learning 2) shows which paths are slow.

9. **"Be a Scientist" is the course's argument for Jana's eval-first brief.**
   Pattern: "How will you evaluate success ... What data do you have ... my instinct is often
   wrong" (`guides/12_starting_your_project.ipynb`). Where: use it as the gate on the production
   plan: Phases 2-4 (Chroma, bge-m3, reranking, RAG evals) each need an eval showing the problem
   before they are built. Serves: Stage 1 discipline. Cost: none.

10. **Model tiering by task.** Pattern: engineering lead on `openai/gpt-5.5`, engineers on
    `gpt-5.4-mini`; Context7 MCP given only to the agents that need it
    (`engineering_team/.../agents.yaml`, `crew.py`). HAVE: `agent/models.py` `authoring_client()` vs
    `local_client()`, routed by `backend/agent_service.py`. Cost: none.

11. **Plausible bugs make good "break it on purpose" exercises.** `2_openai/code/orders.py`
    (`dict.fromkeys(ids, [])` shares one list) and `engineering_team/sandbox_mixed` (money as
    `float` while 49 self-written tests pass). Where: BRIEF §8.5 at the end of each stage.
    Cost: none.

12. **Reason-before-answer field order in schemas.** `WebSearchItem` puts `reason` before
    `query` (`deep_research/planner_agent.py`). Jana's `GrammarError` puts `explanation` last.
    Moving it earlier may help small models, but `CorrectionResult` is Mahi's schema (BRIEF §3.5)
    and changing it changes the eval: an experiment for Mahi, measured with `evals run --k 5`.
    Cost: one eval run.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

Claims that cite files in this slice:

| # | Plan claim (where) | Verdict | What the file actually says |
|---|---|---|---|
| 1 | §2 table: `1_foundations/2_lab2.ipynb`, `guides/09_ai_apis_and_ollama.ipynb` -> "Single `openai.OpenAI` client across Ollama (`http://localhost:11434/v1`) and DeepSeek (`https://api.deepseek.com`)" | CONFIRMED (substance), small wording errors | Both files use the `openai` library with a per-provider `base_url` (one client object per provider, not a single client). Ollama URL matches. The course's DeepSeek URL is `https://api.deepseek.com/v1` (lab 2 cell 9, guide 09); Jana uses `https://api.deepseek.com` (`agent/models.py`). Whether DeepSeek treats both the same is not verifiable from this slice. |
| 2 | §2 table, same files -> "disable reasoning (`reasoning_effort="none"`) on fast structured tasks" | **WRONG** (as a citation) | `guides/09_ai_apis_and_ollama.ipynb` never mentions `reasoning_effort` (grep of the whole slice finds it only in `2_lab2.ipynb`). `2_lab2.ipynb` cell 13 passes `reasoning_effort="none"` once, to OpenAI `gpt-5.4-nano`, with the comment "Reasoning effort can be none, low, medium, high, or xhigh": no advice about structured tasks, Ollama or DeepSeek. Guide 09's only related advice is "Chat models often do better than Reasoning models because Reasoning models can 'over-think' ... It's important to experiment." The real source of Jana's setting is Jana's own measurement (`docs/DECISIONS.md` "Ollama with reasoning off", `agent/models.py` `PROVIDERS["ollama"].request`). Cite that instead. |
| 3 | §1.1 table: `gemma4:26b-a4b` "keep ... `reasoning_effort="none"` for interactive turns" | UNVERIFIABLE (no source in slice) | Jana measured reasoning-off on `gemma4:12b-mlx` only. Re-measure for any new model in the bake-off. |
| 4 | §2 table: `2_openai/deep_research/research_manager.py`, `2_openai/3_lab3.ipynb` -> "Code-orchestrated pipelines over fragile LLM handoffs; explicit Python post-generation guardrails (`lexicon.check`) rather than opaque SDK decorator voodoo" | CONFIRMED, with attribution fixes | `research_manager.py` is code-orchestrated (plan -> parallel searches -> write -> email, one `Runner.run` each) but contains no guardrails and no handoffs; it still uses the Agents SDK for every step. The "fragile handoffs" judgment is in `2_openai/2_lab2.ipynb` cells 42 and 46, not in either cited file. The "voodoo" line is `3_lab3.ipynb` cell 27 ("feels a bit like 'framework voodoo'... simple and clean to implement guardrails explicitly, as separate Runner.run() calls, or checks in your tool implementations"). Cite `2_lab2` and `4_lab4` cell 5 as well. |
| 5 | §2 table and §3.2 item 5 and Phase 4 item 2: `1_foundations/twin/tools.py` (`record_unknown_question`) -> "Capture uncertain/unmapped grammar edge cases as unverified eval candidates (`"verified": false`)" | CONFIRMED as inspiration; WRONG if read as a description | The function exists. It sends a Pushover push ("Recording {question} asked that I couldn't answer") and returns "OK". It stores nothing, has no review flag, and is called at the model's discretion. The plan's version (code detects `rule_id == "OTHER"` and writes a `"verified": false` draft outside `evals/cases/`) is an adaptation, and a better one. Say so in the plan. |
| 6 | Phase 4 "Rejected alternatives": "Autonomous multi-tool loop on every chat message: Causes 3-5x latency spikes and tool-call loops on 12B local models (`agents/guides/09_ai_apis_and_ollama.ipynb`)" | **WRONG** | Guide 09 has no latency figures, no "3-5x", no "12B", and no claim about tool-call loops on local models. What it does say: agents risk "getting into a loop or carrying out more processing than intended" (cost section, general), and "smaller models struggle with the more advanced projects". The 3-5x number is unsourced: measure it or drop it. The decision itself (pre-fetch context in code, one structured call) is well supported by `2_openai/2_lab2.ipynb` cell 16 and `4_lab4.ipynb` cell 5. |
| 7 | Phase 4 item 1: "RAG-augmented Tutor & Explainer (`answer.py` + `ResearchManager` pattern)" | CONFIRMED (shape only) | `ResearchManager` is plan -> fetch in parallel -> write. As a shape for retrieve -> assemble -> one call it fits. It is not a RAG example (it web-searches through a paid hosted tool). Note: once retrieval is done in code before one call, it is code orchestration, not "agentic RAG" in the course's own terms (`2_lab2` cell 16); the phase title overstates it. |

Where this slice argues for or against each phase:

- **Phase 1 (DeepSeek + local switching, bake-off):** FOR provider switching by `base_url`
  (`2_lab2`, guide 09, `3_lab3` cells 5-10) and FOR an empirical bake-off (guide 09 "It's important
  to experiment"; `guides/12` "my instinct is often wrong"). Removing Anthropic: the slice shows
  Claude reachable through an OpenAI-compatible endpoint (`2_lab2` cell 9 `ANTHROPIC_BASE_URL`), so
  dropping the `anthropic` SDK need not drop Claude; but that reverses DECISIONS "Anthropic SDK for
  Claude" and BRIEF §3.1 ("Anthropic API as the comparison model"): record it if Mahi wants it.
  Budget care for DeepSeek runs: `setup/SETUP-mac.md` ("Set a fixed budget ... disable the
  automatic recharge"). Nothing here on a runtime UI switch.
- **Phase 2 (ChromaDB + bge-m3):** nothing in this slice supports it. The only Chroma here is
  CrewAI's built-in memory store (`AGENTS.md` "Short-Term (ChromaDB + RAG)"), a framework default,
  not an argument. `guides/12` argues to measure first: no eval in Jana yet shows retrieval failing.
- **Phase 3 (live Q&A vector store):** weakly related only. Twin's unknown-question capture and
  `SQLiteSession` are about recording conversation; Jana's event log already records it. Nothing
  argues for a second store.
- **Phase 4 (agentic RAG, evaluator loop, RAG evals):** FOR deterministic pre-fetch and a single
  call (`2_lab2`, `4_lab4`, `research_manager.py`). FOR the evaluator loop only in the form Jana
  already has (`ask_german`). Nothing in this slice on RAG metrics. The judge examples here are all
  uncalibrated: do not copy them into Stage 6 as-is.
- **Phase 5 (MCP server):** mild FOR, and a warning. The slice shows MCP only as a client
  (`3_lab3` Context7 teaser, `engineering_team` `mcps=[...]`), and shows a framework bug that broke
  MCP tool names (`patch.py`). For a server: allowlisted tools (`twin/tools.py` `tool_map`) and
  argument validation in code. Server patterns are in `6_mcp/` (another reviewer's slice).
- **Phase 6 (AWS):** nothing in this slice on AWS. The only deploy targets are HF Spaces and
  Render (`4_lab4` cell 21, `RENDER_INSTRUCTIONS.md`), where the free tier sleeps and takes 30-60 s
  to wake: a reminder that serverless cold starts are a latency cost the intent calls a pedagogy
  bug. BRIEF §3.1 keeps SQLite ("Postgres would add operational cost with no benefit").

## 5. Conflicts with Jana's recorded decisions or the brief's non-goals

- **Every framework in this slice vs DECISIONS "No agent framework."** OpenAI Agents SDK (week 2)
  and CrewAI (week 3) are the course's subject, but the course's own text supports Jana's choice
  (learning 1). The revisit trigger in DECISIONS ("When a task needs tools, several steps chosen by
  the model, or a pause for a human") is not met by Stage 4: an MCP server makes Jana the tool, not
  the agent.
- **OpenAI hosted tracing (`trace()`, platform.openai.com/traces) vs local-first and privacy.**
  Traces would carry the learner's German and errors off the machine, and do not work for Ollama.
  Adopt tracing as a local log only.
- **CrewAI `memory=True` (ChromaDB + its own SQLite) vs DECISIONS "Embeddings in SQLite" and the
  event log as the one truth.** A second store to keep consistent; reject.
- **Plan Phase 1 removing `anthropic` vs DECISIONS "OpenAI SDK for OpenAI-compatible providers;
  Anthropic SDK for Claude" and BRIEF §3.1/Stage 7 ("Anthropic API as the comparison model").**
  Not a course conflict but one the plan creates; if Mahi wants DeepSeek as the only cloud model,
  record it in DECISIONS and update BRIEF Stage 7.
- **Plan Phase 6 Postgres/pgvector vs BRIEF §3.1 SQLite and DECISIONS "Embeddings in SQLite".** Not
  supported by anything in this slice.
- **Prompt-only controls** (twin "Only answer questions related to career"; stock picker "Don't
  pick the same company twice"; financial "should not be used for trading decisions") vs Jana's
  rule that deterministic code enforces what matters (DECISIONS key §4). Do not copy the habit.
- **`setup/troubleshooting.ipynb` prints the full API key and suggests `verify=False`** vs
  AGENTS.md ("`.env` holds live keys. Never read, print or commit it"). Lab shortcuts; never adopt.
- **`record_user_details` (collect visitor emails)** vs BRIEF non-goal "Accounts, multi-user".
  Irrelevant to Jana; reject.
- No streaks, gems or gamification appear in this slice; nothing conflicts with the intent's
  rule against them.

## 6. Engineering judgement (Mahi's nine questions)

**Q1 Model choice.** The slice teaches comparison but not a baseline: `1_foundations/2_lab2.ipynb`
ranks 6+ models on one question with one uncalibrated judge (a leaderboard of n=1);
`engineering_team/sandbox_{claude,gpt,mixed}` compares model mixes using tests the agents wrote
themselves (all green, while one stored money as `float`); `guides/12` says evaluation criteria and
a curated dataset come first. For Jana: the baseline and gate already exist (`evals/baselines/`,
`evals/gate.py`); add code-triggered failure capture (learning 3) and make the plan's bake-off
winner land only through `uv run -m evals gate`.

**Q2 RAG vs fine-tuning.** Only `guides/12`: "Agents, RAG or fine-tuning? ... do all of the above
... experiment" with an evaluation and a dataset; and the twin puts the whole profile into the
prompt (context first). No fine-tuning anywhere in the slice. For Jana: stay with prompting,
`ask_german` retry-with-feedback and supplied context; consider fine-tuning only for a failure the
evals show repeating with good context.

**Q3 Long context vs RAG.** The twin uses long context (whole LinkedIn text in the system prompt,
built once in `twin/context.py`) and suggests RAG only as an exercise (`4_lab4.ipynb` cell 23).
Nothing on lost-in-the-middle, prompt caching, or comparing the two with evals. For Jana: the
instructions in `agent/instructions/*.md` are static prefixes, the part prompt caching would reuse
(Anthropic needs explicit cache markers; whether Ollama reuses a shared prefix across calls should
be measured, not assumed). Compare any retrieval against plain context with the evals.

**Q4 Free-form testing.** The slice shows code checks (`3_lab3` cell 35 `if not
review.is_professional`), LLM checkers (`EmailReview`, debate `judge`, `crewai test`) and traces for
debugging ("This is a great way to debug", `2_lab2` cell 31). It never calibrates a judge against
human labels and never does error analysis over many runs. For Jana: grader and `lexicon.check`
first, the Stage 6 judge only after agreement with Mahi's labels is measured, and per-call traces
(learning 2) for error analysis.

**Q5 RAG debugging.** Nothing in this slice (no retrieval pipeline; CrewAI knowledge and memory
are only listed in `AGENTS.md`).

**Q6 Skills vs sub-agents.** `2_lab2` contrasts agents-as-tools (control returns, A -> B -> A) with
handoffs (control passes, A -> B) and finds handoffs unreliable ("I needed to force the tool use
otherwise this didn't work"); CrewAI passes outputs between tasks explicitly with `context:`;
`engineering_team` tiers models (lead on `gpt-5.5`, engineers on `gpt-5.4-mini`) and gives the MCP
tool only to the agents that need it. For Jana: the runtime has no sub-agents and should not; on
the Claude Code side Jana already matches the split (skills share context; `architecture-reviewer`
and `pedagogy-reviewer` run isolated). Model tiering is HAVE (`authoring_client` vs `local_client`).

**Q7 Latency.** Streaming (`Runner.run_streamed`, `1_lab1` cell 12; status lines yielded from
`ResearchManager.run`), parallel waits with `asyncio.gather` (`2_lab2`, `4_lab4`, `guides/11`),
and traces to see where time goes. Nothing on TTFT vs tokens per second or caching. For Jana:
profile first (record `latency_ms` per call with a trace id: learning 2), stream only the slow paths
it finds (learning 8), and keep replacing generation with the bank and code (already done for
drills; `prefetch.py`, `grader.py`).

**Q8 Single vs multi-agent.** The course offers multi-agent freely (parallel writers + picker,
manager with agents-as-tools, a hierarchical crew in `stock_picker`) but its reliable versions are
orchestrator-worker in code (`research_manager.py`, `4_lab4` "the bulletproof way"); it never
uses an eval to justify going multi-agent. For Jana: single structured call per task; any
multi-step job (prefetch, story) is code orchestration over workers, never peer-to-peer agents.

**Q9 Security.** Good: allowlisted dispatch (`twin/tools.py` `tool_map`); code execution isolated
in `docker run --rm` with a timeout (`sandbox_tools.py`); secrets in host env vars, not the repo
(`RENDER_INSTRUCTIONS.md`). Bad, and instructive: `globals().get(tool_name)` dispatch (`4_lab4`);
no path-traversal check on `SANDBOX_DIR / filename`; container keeps network access; `eval()` in
the CrewAI `@tool` example (`AGENTS.md`); scope enforced only by prompt (twin, stock picker);
framework guardrails silently skip middle agents (`3_lab3` cell 28); `verify=False` and a printed
key (`setup/troubleshooting.ipynb`); untrusted remote MCP output fed straight into a model
(`3_lab3` Context7 cell). No red-teaming anywhere. For Jana's Stage 4 MCP server: allowlist tools,
validate every argument in code, never expose an unsubmitted answer, never let a tool write to
`event` except through the same validated path the web app uses, and treat any learner text that
reaches a paid model as untrusted input.

