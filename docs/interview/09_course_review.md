# 9. The course review: what four repos taught, and what was rejected

On 4 December 2026 every course file in Ed Donner's four repos beside Jana was read and
given a verdict for Jana: ADOPT, ADAPT, HAVE (Jana already does it), REJECT, or INFO.
About 1,000 files; `community_contributions/` skipped on Mahi's instruction. The ledgers
are in `docs/review/`; the synthesis is Part 2 of `docs/PLAN_REBUILD.md`.

This chapter is for two kinds of question: "what did you learn from the courses?" and
"how do you evaluate an architecture proposal?"

## 9.1 Coverage, honestly

| Repo | Files | Read in full | Notes |
|---|---|---|---|
| `production/` | 39 | 36 | Images and a lockfile skipped |
| `agents/` weeks 1 to 6, guides, setup | 293 | about 240 | Plus 24 identical copies; generated reports skimmed |
| `llm_engineering/` weeks 1 to 8 | 201 | 115 | 72 sample company documents in week 5 are test data, skipped |
| `undercover/` labs and guides | 80 | 60, plus 11 notebooks as diffs | |
| `undercover/` final build (`week3day5-end`) | 408 | about 300 | Tests partly read by name |

Not checkable: `llm_engineering` week 3 and week 7 training code (Colab links), and the
`alex` project in `production/` (a separate repo). Mahi's own uncommitted edits in five
`llm_engineering` notebooks and four `agents/` files were left untouched.

## 9.2 What each repo is for, in one line

- **`llm_engineering/`**: the model layer. One SDK for many providers, structured output,
  prompt caching, cost per call, RAG and how to measure it, baselines before models, and
  the evidence on fine-tuning.
- **`agents/`**: when an agent is worth it, which is rarely. Code orchestration over
  handoffs, explicit checks over framework guardrails, bounded loops, MCP servers,
  tracing.
- **`undercover/`**: the engineering method Jana copies. Checks from day one; brief, then
  plan, then build; evals with a held-out set and a keep-or-roll-back rule; least
  privilege enforced in code; tests that assert invariants; e2e against stand-ins.
- **`production/`**: deployment. One container on Lambda, cost guards before resources,
  CI/CD with OIDC, and what "public" costs.

## 9.3 The eighteen learnings, and how to say each

Ranked by value to Jana. The "say it" line is the version for an interview.

| # | Learning | Say it | Jana today |
|---|---|---|---|
| L1 | Code decides; the model writes words | "Moving a calculation from the prompt into code cut wrong answers from 36 to 8 of 75 in the course's payout lab. In Jana, grades, schedules and the vocabulary check are code." | HAVE |
| L2 | Record every model call | "You can't optimise latency or cost you haven't recorded. One row per call: trace id, task, model, prompt hash, latency, tokens, retries, outcome." | Missing; Phase 2 |
| L3 | Held-out set, measured noise, keep-or-roll-back | "A change is kept only if it beats the run-to-run noise on held-out cases and worsens nothing past a tolerance." | Gate tolerance is inside the noise; Phase 3 |
| L4 | Baselines before models; show uncertainty | "Always include 'flag nothing' and 'echo the input' rows, and intervals on every number." | Missing; Phase 3 |
| L5 | Production failures become eval candidates | "Overrides and exhausted retries are written as draft cases by code; a human promotes them." | Overrides logged, unused |
| L6 | Calibrate the judge before trusting it | "No course repo calibrates its judge. An undecided judge counts as unknown, never pass." | Stage 6 |
| L7 | Least privilege by construction | "A caller's power is the closed list of functions in its module; tool schemas carry no ids the model could change." | No CLI or MCP yet |
| L8 | MCP as a thin, closed adapter | "Stdio, a few tools over existing functions; resources for context, tools for actions." | Stage 4 |
| L9 | Typed contracts end to end | "Pydantic response models, operation ids, a test against the OpenAPI document." | Routes return `dict[str, Any]` |
| L10 | Same check depth for the web app | "ESLint, vitest at 80%, Playwright with a model stand-in." | tsc and build only |
| L11 | Never lose the user's work | "`useLoad`, `useAction`, `StateMessage`: one vocabulary for loading, empty, failed, retry." | Three bugs |
| L12 | Measure retrieval before buying machinery | "MRR and recall@k before a vector DB; UnderCover ships none." | No retrieval eval |
| L13 | No fine-tuning at this size | "Retrieving five labelled neighbours beat a fine-tune; a frontier fine-tune on little data got worse than its base." | None planned |
| L14 | Static prefix first; stream only validated text | "Caching wants the static part first; streaming German before the check would show unvalidated German." | Static-first already; no streaming |
| L15 | The model is versioned configuration | "A model change goes through the eval gate, never a UI toggle." | Env var; no record of what answered |
| L16 | Cost guards before resources | "Budgets, a concurrency cap, a spend cap, a kill switch." | None |
| L17 | Decide where state lives before compute | "The state decision constrains every deployment option." | SQLite, local |
| L18 | Tests that assert invariants | "Crash between write and projection and recover; dump every response and find no answer; importing the app opens no socket." | Some exist |

### What all four repos agree on, against the hype

Stay with single structured calls until an eval forces otherwise; orchestrate in code;
no agent framework for one-call tasks. The strongest evidence: in UnderCover week 2 day
4, a queue agent was **deleted** and replaced with a code dispatcher. Jana's "no agent
framework" decision stands, with the course's own evidence behind it.

## 9.4 The other plan, and checking an AI-written plan's citations

Another Claude session wrote `docs/PLAN_PRODUCTION_ARCHITECTURE.md`: six phases
(DeepSeek/local switching, ChromaDB + bge-m3, a live Q&A vector store, agentic RAG with
RAG evals, an MCP server, and AWS with Lambda, pgvector, S3, CloudFront and Terraform).
It cited specific course files for each. The review checked every citation against the
file.

**What was found:** of eighteen claims checked, three were confirmed as stated and three
partly; the other twelve were wrong, wrong in detail, misapplied, not in the course, or
unverifiable (the table is in `docs/PLAN_REBUILD.md` 3.1). Examples worth remembering:

- `reasoning_effort="none"` was attributed to a course guide that never mentions it (the
  setting came from Jana's own measurement).
- "3 to 5x latency spikes and tool-call loops on 12B local models" appears nowhere.
- `sidekick.py` was said to use `MAX_RETRIES = 2` with a deterministic fallback; it uses
  `MAX_ATTEMPTS = 3`, an LLM evaluator, and no fallback.
- `mcp_servers.py` was cited as the MCP server; it is client launch configuration. The
  server pattern is `accounts_server.py`.
- "pgvector in UnderCover": there is no vector store anywhere in UnderCover's product.
- An `X-API-Key` was proposed to protect the web routes. In a React bundle the key is
  public and protects nothing; the plan's version also failed open when the key was
  unset, where the course fails closed.
- A prompt-injection screen before every paid call was borrowed from a context (customer
  text before an agent whose tools move money) that Jana does not have; it would add a
  model call to every input.

**The phase verdicts:**

| Phase | Verdict |
|---|---|
| 1. Local/DeepSeek switch with a UI toggle | Keep the bake-off and a DeepSeek baseline; drop the learner-facing toggle (it bypasses the eval gate and contradicts "the app decides"); keep Claude |
| 2. ChromaDB + bge-m3 | Reject the store; test the encoder with a retrieval eval |
| 3. Live Q&A store indexing everything | Reject as designed: the event log already is the structured memory; an LLM summary per event is unvalidated text and a model call in the learner's wait |
| 4. Agentic RAG + evaluator + telemetry | Split: telemetry first; the evaluator exists; RAG evals before any RAG; rewrite and rerank only if a retrieval eval shows a miss a rule-card lookup can't fix |
| 5. MCP server | Keep, in the course's shape: stdio, four tools, two resources, a closed list |
| 6. AWS | Defer (Mahi decided D3: local only) |

**The interview story.** "An AI assistant wrote a plausible architecture plan with
citations. I had every citation checked against the source, and most were wrong in a way
that mattered: invented numbers, misread code, patterns lifted out of the context that
justified them. The lesson I'd apply anywhere: treat an AI-written design doc like an
unverified pull request. Check the claims that carry the decisions, and ask of each
pattern 'what problem was this solving where it came from, and do I have that problem?'"

## 9.5 The nine engineering-judgement questions, by repo

Mahi asked for every ledger to answer nine questions (from an Aishwarya Reganti talk on
AI engineering interviews). Chapter 12 gives the answers in interview form; here is what
the courses contribute to each.

| Q | Topic | What the courses teach |
|---|---|---|
| Q1 | Model choice | Product evals over leaderboards (`bakeoff.py`'s argument); a committed baseline; a model change is a regression-tested change (UnderCover `configuration.py`) |
| Q2 | RAG vs fine-tuning | `llm_engineering` weeks 6 to 8: retrieval of labelled neighbours beat fine-tuning; fine-tune only for repeated failures with good context, or to distil |
| Q3 | Long context vs RAG | Week 2 prompt caching: static prefix first; compare both with an eval, not by intuition |
| Q4 | Testing free-form output | Code checks first, then a judge, then humans; the judge calibrated against labels (no repo does it; Jana's brief requires it) |
| Q5 | Debugging RAG | Week 5 `eval.py`: score retrieval (MRR, recall@k) apart from generation; metadata filters before re-indexing |
| Q6 | Skills vs sub-agents | `agents` week 2 and 4: shared context versus isolated context; handoff cost; model tiering |
| Q7 | Latency | Profile traces first; TTFT versus tokens per second; caching; streaming; replace needless model calls with code |
| Q8 | Single vs multi-agent | Single until evals force otherwise; orchestrator-worker over peer-to-peer; UnderCover deleted its agent for a dispatcher |
| Q9 | Security | Least privilege in code (`agent/api.py`, `tools.py`), untrusted input isolated, every tool call validated outside the model, red-team sets |
