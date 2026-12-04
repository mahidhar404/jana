# Ledger: `llm_engineering/` weeks 1-4, guides, setup, extras, root (course files only)

Reviewer slice: `/Users/mahidhargedela/Desktop/germaninstructor/llm_engineering/` minus every
`community-contributions` folder, `__pycache__` and `.gradio`. Read only; nothing run.
Status: COMPLETE.

## 0. Facts that change how to read this slice

- **Mahi has local edits in the course repo** (`git status`, read only): `week1/day1.ipynb`
  (Vertex AI client), `week1/day2.ipynb`, `week2/day2.ipynb` (rewired to `gemma4:12b-mlx`
  via Ollama), `week2/day4.ipynb` and `week2/day5.ipynb` (Vertex `vertex_client`, Gemini
  image and Gemini TTS). `pyproject.toml` and `uv.lock` are deleted in the working tree.
  Where it matters I read the upstream version with `git show HEAD:<path>`. Upstream
  `week2/day5` uses OpenAI `gpt-image-1-mini` and `gpt-4o-mini-tts`; Mahi's copy uses
  `gemini-2.5-flash-image` and `gemini-2.5-flash-preview-tts` (24 kHz PCM).
- **Week 3 (HuggingFace pipelines, tokenizers, models/quantization, Whisper meeting
  minutes) is not in this repo.** Each `week3/dayN.ipynb` is one Markdown cell with a
  Colab link. I made no network calls, so the HF/quantization/Whisper content is
  UNVERIFIABLE from this slice. Only `week3/visualizer.py` (logprobs) has code.
- **Week 4 here is day3-day5 only** (Python to C++/Rust code generation). There is no
  week4 day1/day2 in the folder.
- **No root `AGENTS.md`** in `llm_engineering/`; the root has `README.md`, `LICENSE`,
  `environment.yml`, `.gitignore`, `.python-version`, `.cursorignore`.

## 1. Coverage

| | Count | Files |
|---|---|---|
| Files in slice | 56 | week1 10, week2 11, week3 6, week4 5, guides 14, setup 4, extras 5, root 1 (README.md) |
| Read in full (code and markdown cells; notebook outputs stripped) | 49 | everything not listed below, including `week4/system_info.py` |
| Skimmed | 5 | `setup/diagnostics.py` (method list + first 40 lines: a setup probe), `setup/SETUP-new.md` (read with long lines cut at 300 chars), `extras/trading/trades_claude.py`, `trades_gemini.py`, `trades_gpt-4o.py` (each is 59-119 near-identical generated `trade()` functions used as fine-tuning data; read the header and ~10 functions of each) |
| Skipped | 2 | `week2/hamlet.txt` (public-domain text, the caching payload; head only), `week2/prices.db` (binary SQLite; schema and row count only) |

Root `LICENSE`, `environment.yml` and dotfiles are not counted.
The week2 count is 11, not the 12 the coordinator listed: day1-5, extra, EXERCISE,
hamlet.txt, prices.db, revealer.py, scraper.py.

## 2. Per-file table

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `README.md` | Course map; use Ollama first; monitor API spend; cheapest model per provider | INFO | Cost discipline matches `docs/PROCESS.md` asking before paid runs. |
| `week1/day1.ipynb` | First chat call; system vs user prompt; `messages_for()` builder (Mahi's copy: Vertex AI OpenAI endpoint with hourly token refresh) | HAVE | `agent/instructions/*.md` + `agent/tasks.py` build messages per task. |
| `week1/day2.ipynb` | Chat Completions is plain HTTP; the `openai` SDK is a thin wrapper; OpenAI-compatible endpoints (Gemini, Ollama `localhost:11434/v1`, `api_key='ollama'`) | HAVE | `agent/models.py` `PROVIDERS` + `OpenAICompatible`. |
| `week1/day4.ipynb` | `tiktoken` tokenisation; LLM calls are stateless, "memory" is resending history, and you pay for it each turn | ADAPT | Jana's tutor/story resend history. Measure German token cost per model (German compounds tokenise worse in English-centric tokenisers); log `input_tokens` per turn, which `Generation` already carries. |
| `week1/day5.ipynb` | Two-step LLM pipeline (select links, then write brochure); one-shot JSON example in the system prompt; `response_format={"type":"json_object"}`; streaming with `stream=True` | HAVE / ADAPT | JSON mode = DeepSeek path in `models.py` (`json_object`, schema checked by Pydantic). Streaming: Jana does not stream; see learning 3. |
| `week1/scraper.py` | BeautifulSoup fetch, strip script/style, truncate to 2,000 chars | REJECT | Jana's corpus is local and ingested once (`backend/ingest/`); no web scraping. |
| `week1/solution.py` | Day-1 summariser as a module against Ollama | HAVE | Same pattern as `OpenAICompatible`. |
| `week1/solutions/day1_with_ollama.ipynb` | Day 1 redone with `OpenAI(base_url=localhost:11434/v1)` | HAVE | As above. |
| `week1/solutions/day2 SOLUTION.ipynb` | Same with the native `ollama` Python package | REJECT | Jana deliberately uses the OpenAI SDK for Ollama (one adapter for three providers, `DECISIONS.md`). |
| `week1/week1 EXERCISE.ipynb` | Exercise stub: technical tutor on GPT and Llama | INFO | |
| `week1/solutions/week1 SOLUTION.ipynb` | Tutor with streaming GPT + `ollama.chat`; strips code fences from the stream | INFO | Fence-stripping by string replace is the fragile parsing the brief forbids; Jana uses schemas. |
| `week2/day1.ipynb` | Seven providers through one SDK; `reasoning_effort` minimal/low; LiteLLM cost via `response._hidden_params["response_cost"]`; prompt caching (static prefix first; OpenAI implicit, Anthropic explicit +25% write / 10x cheaper read, Gemini implicit/explicit); two bots in conversation by role-swapping history | ADAPT | Cost: Jana logs tokens but no price; add a static price table (learning 2). Caching: order instruction + rules before learner text (learning 4). Role-swap is how `story.py` NPC turns would be built. LiteLLM REJECTED in `DECISIONS.md`. |
| `week2/day2.ipynb` | Gradio Interface, streaming generators, model dropdown, `share=True`, basic `auth=` (Mahi's copy: all local gemma4, "creative" = temperature 1.3) | REJECT (Gradio) / INFO | Jana has React + FastAPI. Temperature as a "second model" is a teaching hack, not a comparison. |
| `week2/day3.ipynb` | `chat(message, history)`; system prompt as business context; one-shot example in the system prompt; keyword-triggered context injection (`if 'belt' in message`) | HAVE / ADAPT | Keyword injection is RAG at its crudest: deterministic, zero-latency. Jana can inject the grammar rule card for a rule the learner just failed by `rule_id` lookup, no vector search (learning 5). |
| `week2/day4.ipynb` | Tool calling: JSON-schema function spec, `finish_reason=="tool_calls"`, `handle_tool_calls`, `while` loop until no tool call, SQLite-backed tool | REJECT for runtime / ADAPT for Stage 4 | `DECISIONS.md` "No agent framework" holds: every Jana task is one structured call. The tool spec shape (name, description, strict params, `additionalProperties: false`) is what Stage 4's MCP tools need. The unbounded `while` loop has no step limit: a pattern to avoid. |
| `week2/day5.ipynb` | Multimodal assistant: tool call + image gen + TTS in one turn; `gr.Blocks`; TTS returns audio bytes (upstream OpenAI `gpt-4o-mini-tts` voice `onyx`; Mahi's Gemini TTS 24 kHz PCM) | REJECT (image) / INFO (TTS) | Images: intent rules out decoration (flashcard design uses the story sentence, not stock pictures). TTS: Jana's decision is "real recordings first, synthesis last" (`backend/audio.py`); cloud TTS is only a candidate for the synthesis fallback, and BRIEF lists TTS/ASR as non-goals. |
| `week2/extra.ipynb` | Same SVG prompt across 8 models via OpenRouter, timing each with `datetime`, catching per-model errors | ADAPT | The shape of a bake-off: same input, many models, per-model latency, failure kept as a row. `evals/bakeoff.py` + `evals/runner.py` already do this with more rigour. |
| `week2/week2 EXERCISE.ipynb` | Build the tutor with UI, streaming, model switch, a tool, audio in/out; names "a language tutor" as a use | INFO | |
| `week2/revealer.py` | Animate SVG elements in a notebook | REJECT | Notebook display only. |
| `week2/scraper.py` | Copy of `week1/scraper.py` (duplicate) | REJECT | As above. |
| `week2/hamlet.txt` | Long static payload for the prompt-caching demo | INFO | |
| `week2/prices.db` | SQLite table backing the tool demo | INFO | |
| `week3/day1.ipynb` | Colab link only (Colab intro) | INFO | Content off-repo. |
| `week3/day2.ipynb` | Colab link only (HF pipelines) | INFO / UNVERIFIABLE | Content off-repo. |
| `week3/day3.ipynb` | Colab link only (tokenizers) | INFO / UNVERIFIABLE | Content off-repo; would matter for German tokenisation. |
| `week3/day4.ipynb` | Colab link only (models; quantization in the course videos) | INFO / UNVERIFIABLE | Content off-repo; would matter for picking a quantised local German model. |
| `week3/day5.ipynb` | Colab link (meeting minutes: Whisper + LLM) plus a cell calling `visualizer` | INFO / UNVERIFIABLE | Whisper content off-repo. Jana already uses whisper.cpp offline in `ingest/clips.py`. |
| `week3/visualizer.py` | `TokenPredictor`: streams with `logprobs=True, top_logprobs=3, temperature=0, seed=42`, graphs top token vs alternatives | ADAPT (later) | Logprobs on the corrected token give a confidence signal for the correction task: low-margin corrections could be routed to the remote model or flagged as uncertain. Needs measurement; whether Ollama's OpenAI endpoint returns logprobs for gemma4 is unverified here. |
| `week4/day3.ipynb` | Code generation Python to C++ across four frontier models; the generated code is compiled, run and its output compared; speed-up is the metric | ADAPT | The method, not the task: generated output is judged by executing a deterministic check, not by reading it. Jana's equivalent is `lexicon.check` + `grader.py` on generated drills. |
| `week4/day4.ipynb` | Same port across 9 models incl. local (qwen2.5-coder, deepseek-coder-v2, gpt-oss:20b) via one `clients` dict; Gradio UI; results table with one FAIL | ADAPT | Model-to-client registry = `PROVIDERS`. Ranking a local model above frontier ones on a specific task supports Stage 7's local-vs-API report. |
| `week4/day5.ipynb` | Harder port (Rust): 6 of 9 models FAIL (wrong output), the leaderboard order inverts from day 3 | ADOPT (as evidence) | The strongest argument in the slice for product evals over leaderboards: the day-3 winner (Gemini 2.5 Pro) fails day 5. Supports Jana's bake-off on Mahi's own cases before choosing a model (`PLAN_PRODUCTION_ARCHITECTURE.md` §1.1). |
| `week4/styles.py` | CSS for the Gradio UI | REJECT | Gradio only. |
| `week4/system_info.py` | Probes OS, CPU, toolchain so the LLM can tailor compile flags | INFO | Pattern: give the model facts code can measure instead of asking it to guess. |
| `guides/01_intro.ipynb` | Index of the guides | INFO | |
| `guides/02_command_line.ipynb` | Links to ChatGPT briefings | INFO | |
| `guides/03_git_and_github.ipynb` | PR etiquette: small PRs, clear outputs, no LLM artefacts | INFO | |
| `guides/04_technical_foundations.ipynb` | ChatGPT vs API, `.env`, networking, uv | INFO | |
| `guides/05_notebooks.ipynb` | Kernel, execution order, `tqdm`, `!` commands | INFO | |
| `guides/06_python_foundations.ipynb` | Links to Python briefings; NameErrors | INFO | |
| `guides/07_vibe_coding_and_debugging.ipynb` | Include the date, ask for simple code, cross-check with a second LLM, build in small tested steps | HAVE | `docs/PROCESS.md` small steps + review agents. |
| `guides/08_debugging.ipynb` | Reproduce in 10 lines, simplify, then ask | HAVE | `docs/PROCESS.md`. |
| `guides/09_ai_apis_and_ollama.ipynb` | `openai` SDK is just HTTP; base URLs for Anthropic, DeepSeek (`/v1`), Gemini, Grok, Groq, OpenRouter, Ollama; costs and agent loops; Agents SDK / CrewAI / LangGraph / AutoGen provider swaps; "chat models often do better than reasoning models ... can over-think" | HAVE | `agent/models.py`. The over-thinking note is the same lesson as `DECISIONS.md` "Ollama with reasoning off". Near-identical to `agents/guides/09` (diff: model names, one framework section). |
| `guides/10_intermediate_python.ipynb` | Comprehensions, generators, `yield from`, classes/Pydantic links | INFO | |
| `guides/11_async_python.ipynb` | `async`/`await`, `asyncio.gather` on one thread | ADAPT (small) | Overnight `prefetch.py` and k=5 eval runs could fan out remote calls with `gather`; local Ollama gains little (one GPU). |
| `guides/12_starting_your_project.ipynb` | Be a scientist: define the eval and the dataset first, prototype, experiment; start small | HAVE | This is BRIEF's eval-first premise; Stage 1 is it. |
| `guides/13_frontend.ipynb` | Links: HTML/JS/TS/React/Next | INFO | Jana's `web/` exists. |
| `guides/14_docker_terraform.ipynb` | Links: Docker and Terraform briefings | INFO | Relevant only to Phase 6, and only as background. |
| `setup/SETUP-new.md` | uv, Cursor, `.env`, auto-recharge off | INFO | |
| `setup/diagnostics.py` | `Diagnostics` class: system, files, git, `.env`, venv, packages, network, env vars to `report.txt` | INFO | |
| `setup/diagnostics.ipynb` | Runs the above | INFO | |
| `setup/troubleshooting.ipynb` | Kernel, `.env` checks; prints the key in full to the notebook | REJECT | Printing the key is what Jana's rule "never read, print or commit `.env`" forbids. |
| `extras/trading/prototype_trader.ipynb` | Distillation: frontier models write example code, which becomes a fine-tuning set for a 7B code model (`Qwen/CodeQwen1.5-7B`); token-length histogram and a 320-token cutoff; push to HF Hub; no train/test split ("if we had more data, we would") | REJECT now / INFO | Fine-tuning is not in BRIEF's stages. If it ever comes (Q2), the missing held-out split is the mistake to avoid: Mahi's verified cases must stay out of any training set. Ties to week 7. |
| `extras/trading/trades_claude.py` | 70 generated `trade()` functions (training data) | INFO | Data, not a pattern. Skimmed. |
| `extras/trading/trades_gemini.py` | 59 generated `trade()` functions | INFO | Skimmed. |
| `extras/trading/trades_gpt-4o.py` | 119 generated `trade()` functions | INFO | Skimmed. |
| `extras/community/prototype_signal.ipynb` | Fetch a year of price data, dump it as JSON into one prompt, `tiktoken` to count tokens first, stream a Buy/Sell/Hold answer from llama3.2 or gpt-4o-mini | REJECT | Long-context stuffing with no evaluation and free-text output; the opposite of Jana's schema + eval discipline. The token count before sending is the one good habit. (Lives under `extras/community/`, not a `community-contributions` folder, so I reviewed it.) |

## 3. Top learnings (ranked by value to Jana)

1. **Rank models on your own task, checked by execution, not on leaderboards.**
   `week4/day3`, `day4`, `day5`: the same prompt goes to 9 models through one
   `clients` dict, and each output is compiled, run and compared. Gemini 2.5 Pro wins day 3
   and fails day 5; 6 of 9 fail the harder task; a 20B local model beats GPT-5.
   Where: already `evals/runner.py` + `evals/bakeoff.py`; make it a rule in
   `docs/PROCESS.md` that a model or instruction change re-runs `evals gate`.
   Serves: Stage 1 and Stage 7, "never show unvalidated German". Cost: none.
2. **Record cost per call, not only tokens.** `week2/day1` prints input, output, cached
   tokens and `response._hidden_params["response_cost"]` from LiteLLM. Jana's
   `Generation` (`agent/models.py`) has tokens and latency but no price, and the report
   shows mean latency only. Add a static `PRICES` table ($/Mtok input, cached input,
   output, dated) in `evals/report.py`; report cost per case, per k=5 run and per 1,000
   learner turns, and p50/p95 latency beside the mean. Serves: Stage 7 ("latency, cost"
   are BRIEF §6 metrics). Cost: about 40 lines; no LiteLLM (DECISIONS rejects it).
3. **Prompt caching: static prefix first, variable input last.** `week2/day1` cells 53-55:
   OpenAI caches exact prefixes automatically; Anthropic needs explicit marking (+25% to
   write, about 10x cheaper to read); Gemini has both. Jana's instructions (correction
   rules, taxonomy, schema) are static per task; check that `agent/instructions.py`
   renders them before any learner text, then read `prompt_tokens_details.cached_tokens`
   to confirm hits. Serves: latency (intent: "latency is a pedagogy bug") and Stage 7 cost.
   Cost: low. Confidence: medium that DeepSeek and Ollama also reuse a shared prefix
   (DeepSeek's disk cache, Ollama's KV cache for a loaded model); measure, do not assume.
4. **Deterministic context injection before any retrieval machinery.** `week2/day3` adds
   a line to the system prompt when the message contains "belt". The Jana version: when a
   learner fails `PREP_DAT_FIXED`, inject that rule's card from `context/grammar_rules.toml`
   and the learner's last two errors on it, looked up by `rule_id` in SQLite. Zero
   latency, exact, testable. This is the baseline the plan's Phases 2-4 must beat on an
   eval before ChromaDB is added (DECISIONS key §6, "measure before adding retrieval").
   Serves: encoding context, retrieval. Cost: low.
5. **Streaming for perceived latency, but only after validation.** `week1/day5`
   `stream_brochure`, `week2/day2-3` generators. Jana cannot stream German that
   `ask_german` has not yet checked (intent: never show unvalidated German). ADAPT:
   stream the English explanation fields only, or measure time to first token first:
   with 1.25 s mean on gemma4 locally, streaming may buy little. Add TTFT to `Generation`
   for remote models before deciding. Serves: absence of friction. Cost: medium.
6. **Generated drills checked by running the deterministic grader on them.** `week4`'s
   method applied to Jana: every generated drill in `bank.py` should be graded by
   `grader.py` against its own answer key (accepted answer passes, each distractor fails)
   and by `lexicon.check`, before it is stored. BRIEF Stage 3 asks for "exactly one
   accepted answer"; I did not verify whether `bank.py`/`generation.py` already do the
   grader round-trip. Serves: never show unvalidated German. Cost: low.
7. **Tool schemas strict and loops bounded.** `week2/day4` `price_function`
   (`additionalProperties: false`, required fields, one-line description) is the shape
   Stage 4's MCP tools need. Its `while finish_reason == "tool_calls"` loop has no step
   limit; if Jana ever loops, cap it. Serves: Stage 4. Cost: low.
8. **Reasoning off for short structured tasks.** `week2/day1` `reasoning_effort`
   minimal/low; `guides/09` "reasoning models can over-think". HAVE:
   `PROVIDERS["ollama"].request = reasoning_effort none` with the measured 2.6 s to 0.3 s.
9. **Logprobs as a confidence signal.** `week3/visualizer.py` `TokenPredictor`
   (`logprobs=True, top_logprobs=3`). Low top-1 probability on a corrected token could
   mark a correction as uncertain or route it to the remote model. ADAPT later, after
   Stage 6; unverified whether Ollama's OpenAI endpoint returns logprobs for gemma4.
10. **Statelessness means history costs tokens every turn.** `week1/day4`. Cap and
    summarise the tutor/story history window; chart `input_tokens` per turn so growth is
    visible. Serves: latency, cost. Cost: low.
11. **Distil only with a held-out set.** `extras/trading/prototype_trader.ipynb`
    generates training data from frontier models for a 7B model and skips the test split.
    Not for now (Q2); if ever, Mahi's verified cases are the untouchable test set.
12. **Fan out remote eval calls with `asyncio.gather`.** `guides/11`. Speeds k=5 runs on
    DeepSeek/Anthropic; useless on one local GPU. Cost: low; only if eval wall time hurts.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

No claim in the plan cites a file inside this slice by path. Three cite files with a
near-identical twin here, or a topic taught here:

| Plan claim | Verdict | What the files say |
|---|---|---|
| §2 row 1: `agents/guides/09_ai_apis_and_ollama.ipynb` is the source for "single `openai.OpenAI` client across Ollama (`http://localhost:11434/v1`) and DeepSeek" | CONFIRMED (via the twin) | `llm_engineering/guides/09` (differs from the agents copy only in model names and the agent-framework section) shows exactly this, with DeepSeek at `https://api.deepseek.com/v1`. Jana uses `https://api.deepseek.com` without `/v1`; both are accepted by DeepSeek as far as I know (medium confidence). |
| Same row: the guide is the source for "disable reasoning (`reasoning_effort="none"`) on fast structured tasks" | WRONG as a citation | Guide 09 never mentions `reasoning_effort`. It says only "chat models often do better than reasoning models because reasoning models can over-think". `reasoning_effort` appears in `week2/day1` (values minimal/low for OpenAI). The `none` setting and its measurement come from Jana's own `docs/DECISIONS.md` and `agent/models.py`. Cite those. |
| Phase 4 rejected alternative: "3-5x latency spikes and tool-call loops on 12B local models (`agents/guides/09_ai_apis_and_ollama.ipynb`)" | WRONG (via the twin; the agents reviewer should confirm on the agents copy) | Guide 09 says agents can "get into a loop or carry out more processing than intended" (a cost warning) and that small local models (llama3.2) "may struggle with the more advanced projects". It gives no 3-5x figure, does not mention 12B models, and does not mention tool-call loops on local models. The figure is unsourced; measure it or drop it. |
| Phase 1 rejected alternative: "LiteLLM (`llm_engineering/week5`)" | PARTLY: LiteLLM is taught in this slice at `week2/day1` | `week2/day1` calls LiteLLM Ed's "personal fave" and uses it for cost (`_hidden_params["response_cost"]`) and caching stats. Week 5 is outside my slice (UNVERIFIABLE here). The rejection reason stands, but the plan should note the one thing LiteLLM gave the course that Jana lacks: per-call cost (learning 2). |

Where this slice argues for or against each phase:

| Phase | For | Against |
|---|---|---|
| 1 DeepSeek/local switch, bake-off | `guides/09`, `week2/day1`, `week4/day4` (one SDK, many endpoints; bake-off on the real task). `week4/day5` is the best evidence for running the bake-off before choosing. | Nothing here supports removing Anthropic: `week2/day1` uses both the OpenAI-compatible and the native Anthropic SDK. A one-click topbar switch is a dev control; intent says "the app decides". Keep it out of the learner's way. |
| 2 ChromaDB + bge-m3 | Nothing in this slice (vector stores start in week 5). | `week2/day3` shows deterministic injection first; DECISIONS "embeddings in SQLite" revisit trigger (100k vectors or a second writer) is not met. |
| 3 Live Q&A vector store | Nothing. | `week1/day4`: "memory" is context you choose to send; logging every Q&A to the event log is right, the vector store is the unproven half. |
| 4 Agentic RAG + RAG evals | `guides/12` (define the eval and dataset first) supports building RAG evals before RAG. | `week2/day4`'s unbounded tool loop is the pattern the plan itself rejects; fine. |
| 5 MCP server | `week2/day4` tool schema shape. | Nothing. |
| 6 AWS | `guides/14` is two links to ChatGPT briefings; no argument. | Nothing in the slice needs a cloud deploy; BRIEF §3.1 says SQLite, one user, one machine. |

## 5. Conflicts with Jana's recorded decisions or the brief's non-goals

- **LiteLLM** (`week2/day1`, "personal fave") vs `DECISIONS.md` "OpenAI SDK ...;
  Anthropic SDK": Jana's decision holds. Gap to close: cost per call (learning 2).
- **Tool-calling loop** (`week2/day4`, `day5`) vs `DECISIONS.md` "No agent framework" and
  "every task is one structured call": keep Jana as is; revisit only when a task needs
  model-chosen steps.
- **Gradio UIs** (`week2`, `week4`) vs Jana's React app: reject.
- **TTS and image generation** (`week2/day5`) vs BRIEF §1 non-goal "speech recognition or
  text-to-speech" and DECISIONS "real recordings first, synthesis last". Note: Jana
  already has Hören/Sprechen with browser speech and whisper clips, so the BRIEF non-goal
  is itself out of date relative to the product. Mahi should reconcile BRIEF with
  DECISIONS; nothing in this slice decides it.
- **Printing API keys** (`setup/troubleshooting.ipynb` prints the key in full) vs
  AGENTS.md "never read, print or commit `.env`".
- **Free-text output parsed by string replace** (`week1` solution strips code fences;
  `week4` strips ```` ```cpp ````) vs BRIEF §2 "free-text output is never parsed with regex".
- **Fine-tuning** (`extras/trading`, week 3/7 Colabs) is outside BRIEF's stages.
- **Mahi's local edits in the course repo** (Vertex AI, gemma4 rewiring of week1/2): not
  a Jana conflict, but AGENTS.md says the course repos are never edited. They were
  edited by Mahi for his own study; reviewers should read upstream with `git show HEAD:`.

## 6. Engineering judgement (Mahi's nine questions)

- **Q1 Model choice.** Slice teaches: `week4/day3-5` rank models on the exact task with an
  executable check, and the ranking inverts between two tasks; `guides/12` "come up with
  an evaluation criteria, develop a curated dataset, test". No baseline file, no feedback
  of production failures into the set. Jana: already has the baseline (gemma4 45/50) and
  the gate; add the rule that a model swap is a gated change, and capture learner-flagged
  wrong corrections as `"verified": false` candidates.
- **Q2 RAG vs fine-tuning.** Slice teaches: prompting and context injection first
  (`week1`, `week2/day3`); fine-tuning appears only as distillation of frontier outputs
  into a 7B model (`extras/trading`), with no held-out split. Jana: no fine-tuning; if a
  rule fails repeatedly with good context on the local model, distillation from the
  remote model is the path, tested on Mahi's untouched cases.
- **Q3 Long context vs RAG.** Slice teaches: whole-Hamlet-in-the-prompt with prompt
  caching (`week2/day1`), and the cost of resent history (`week1/day4`); token counting
  before sending (`extras/community/prototype_signal`). Nothing on lost-in-the-middle.
  Jana: the syllabus context per task is small; order static prefix first for caching;
  compare "rule card injected" against any retrieval on an eval.
- **Q4 Free-form testing.** Slice teaches: code checks only (compile, run, compare output
  in `week4`); no LLM judge, no human labels, no tracing. Jana: code checks are in place
  (`scoring.py`, `lexicon.check`); the judge and its calibration against Mahi's labels
  are Stage 6 and come from elsewhere.
- **Q5 RAG debugging.** Nothing in this slice (RAG starts in week 5).
- **Q6 Skills vs sub-agents.** Nothing in this slice. The nearest is model tiering:
  cheapest model per provider (`README.md`), and `week2/day1` two models in one
  conversation. Jana already tiers (remote for German the learner learns from, local for
  English).
- **Q7 Latency.** Slice teaches: streaming for perceived latency (`week1/day5`, `week2`);
  reasoning effort as a latency dial (`week2/day1`); prompt caching (`week2/day1`);
  `extra.ipynb` times each model. No TTFT vs tokens/s split, no profiling. Jana: record
  TTFT and p95, cache the static prefix, stream only validated or English text, and keep
  replacing calls with code (grader, lexicon) as now.
- **Q8 Single vs multi-agent.** Slice teaches: a two-step pipeline (`week1/day5`) and one
  assistant with tools (`week2/day4-5`); `week1/day5` calls the pipeline "the first
  example of agentic design patterns". Nothing on orchestrator-worker. Jana: single
  structured call per task, as decided.
- **Q9 Security.** Slice teaches little and some anti-patterns: Gradio `auth=("ed",
  "bananas")` hard-coded, `share=True` public tunnels, `exec()` of user code
  (`week4 run_python`), compiling and running model-written code, printing keys
  (`setup/troubleshooting`). `week2/day4` does parameterise its SQL. Jana: keep model
  output away from `exec`; any future MCP tool validates its arguments in code (Pydantic)
  outside the model; secrets never printed.
