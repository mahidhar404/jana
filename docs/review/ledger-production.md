# Ledger: `production/` (Ed Donner, AI Engineer Production Track)

Reviewer slice: `/Users/mahidhargedela/Desktop/germaninstructor/production/`, course files only
(per Mahi's 4 December update, every `community_contributions` folder is out of scope).
Read-only review; nothing in `production/` or Jana was edited or run.

## 1. Coverage

| Count | Files |
|---|---|
| Files in slice (course files, `.git` excluded) | **39** |
| Read in full | **36**: `README.md`, `AGENTS.md`, `LICENSE`, `.gitignore`; `week1/` all 8 (`day1.md`, `day1.part2.md`, `day2.md`, `day3.md`, `day3.part2.md`, `day4.md`, `day5.md`, `prior_day5_app_runner.md`); `week2/` all 5 (`day1.md` to `day5.md`, day5 read in two pages); `week3/README.md`, `week4/README.md`; `finale/README.md`, `finale/pyproject.toml`, `finale/.python-version`; `guides/01` to `guides/14` (all 14 notebooks; text of every cell extracted with a JSON read, not executed; the ChatGPT share links they point to were **not** followed, as there are no network calls) |
| Skimmed | **1**: `finale/uv.lock` (lockfile: read the header and the list of all 78 package names, not the hashes) |
| Skipped | **2**: `assets/course.png`, `assets/finale.png` (images, course banners) |
| Out of scope by Mahi's update | `community_contributions/` (34 files) and `guides/community_contributions/` (2 notebooks). Note for honesty: before the update arrived I had already read all 34 top-level contribution files and skimmed the two cheat-sheet notebooks. They are **not** in the table below and nothing in sections 3 to 6 depends on them, except one cross-reference flagged as such in section 4. |

Two cross-slice reads, read-only, for the plan checks only: `agents/guides/09_ai_apis_and_ollama.ipynb`
was diffed against `production/guides/09_ai_apis_and_ollama.ipynb` (they differ in three places,
listed in section 4), and `agents/guides/11_async_python.ipynb` is byte-identical to the
production copy.

Jana files read for context: `docs/PLAN_PRODUCTION_ARCHITECTURE.md` (in full),
`docs/TECH_STACK.md`, `docs/DECISIONS.md`, `docs/SPEC.md`, `docs/BRIEF.md` (sections 1 and the
stage headings), `intent/intent.md`. Checked in code: `backend/web.py` has `/api/health`
(line 800); Jana has no `Dockerfile`, no `.github/`, no `infra/`, and no streaming response.

## 2. Per-file table

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| `README.md` | Course map, "the deal" (embrace roadblocks, verify what LLMs suggest), how to contribute | INFO | Course admin. |
| `AGENTS.md` | Agent instructions for helping students; the dated "changes since the videos" list (App Runner closed to new customers 30 Apr 2026; ECS Express makes an always-charged load balancer; new AWS sign-up; Clerk 7; GitHub OIDC `sub` change after 15 Jul 2026; Bedrock ids) | ADAPT | The pattern worth taking is a **dated changelog of external drift** kept next to the agent instructions, so an agent checks it before trusting its own memory. Jana's `AGENTS.md`/`docs/STATUS.md` could carry a short "external facts that changed" list (Ollama tags, DeepSeek model ids, Wortliste edition). Also the source for the plan's App Runner and ECS Express claims (confirmed, section 4). |
| `LICENSE` | MIT, Ed Donner 2025 | INFO | None. |
| `.gitignore` | Standard Python ignore plus `finale/` generated files | HAVE | Jana's `.gitignore` already guards `.env` and `data/`; hooks in `.claude/hooks/guard-bash.sh` go further. |
| `week1/day1.md` | Deploy a three-file FastAPI app to Vercel in minutes | INFO | Vercel Python functions cannot hold Jana's SQLite event log or reach local Ollama. Teaches only "ship something live on day one". |
| `week1/day1.part2.md` | Keys as platform env vars; LLM call per page view; cold start note | INFO | Jana already keeps keys in `.env` and never in code. The "call the model on every page view" pattern is the opposite of Jana's exercise bank (D5). |
| `week1/day2.md` | Next.js Pages Router + FastAPI `api/`; Server-Sent Events streaming with `StreamingResponse` and `EventSource`; Markdown rendering | ADAPT | Streaming is the one idea that touches Jana's latency rule: perceived latency for long English explanations (`explain.py`, `tutor.py`). But Jana's German must pass `lexicon.check` **before** it is shown, so token streaming of German is ruled out by "never show unvalidated German". Stream only English-only fields, or stream a "checking" state. Next.js itself: REJECT (Jana is Vite + React, decision on record). |
| `week1/day3.md` | Clerk sign-in; JWT verified in FastAPI against JWKS (`ClerkHTTPBearer`); the 60-second token note | REJECT (for now) | Accounts are a brief non-goal. If Jana goes public (intent change log, 2 Sep), this is the reference pattern: third-party identity, backend verifies a signed token per request, `sub` as the user key. Kept as the "if" path, see section 5. |
| `week1/day3.part2.md` | Clerk Billing: plans, `PricingTable`, `<Show when={{plan}}>` gate, per-plan usage limits | REJECT | Payments are a brief non-goal; a paywall gate also adds friction the intent counts against fun. Note: the gate is client-side only in the course code; a real one would also be checked on the server. |
| `week1/day4.md` | Pydantic request model (`Visit`); system + user prompt split; POST; the "this is a demo, not HIPAA" security list | HAVE | Jana validates every request and every model output with Pydantic (`agent/schemas.py`, `web.py`). The course's three-heading Markdown output is weaker than Jana's schema-checked JSON. |
| `week1/day5.md` | **One Docker image, FastAPI serving the built frontend and the API, run on Lambda through the Lambda Web Adapter and a Function URL with `RESPONSE_STREAM`**; budgets at $1/$5/$10 first; IAM user not root; MFA; reserved concurrency 4 as a free ceiling (never provisioned concurrency); `--platform linux/amd64`; Throttle (concurrency 0) as the emergency stop; why not ECS Express or App Runner | ADAPT | The best-fit deployment shape in the slice for a single-user app, because Jana already serves its built web app from FastAPI (`backend/static/app/`), exactly as `api/server.py` does here. Adapt because Lambda's container is stateless and Jana's state is a local SQLite event log, and Jana's main model is local Ollama, which Lambda cannot reach. Take: budgets before resources, reserved concurrency as a hard cap, throttle as kill switch, amd64 build on an M5. |
| `week1/prior_day5_app_runner.md` | The old App Runner path: always-on instance ($5-6/month), `/health` check, pause to save money | REJECT | Kept by the course for reference only; App Runner is closed to new customers. Read to confirm the cost comparison in `day5.md`. |
| `week2/day1.md` | Digital twin chat; stateless model vs memory; per-session JSON files as memory; `/sessions` listing | HAVE | Jana's memory is far stronger: an append-only `event` table with projections (`events.py`, `project.py`). The lesson "the model is stateless, memory is yours" is already Jana's D2. |
| `week2/day2.md` | Context assembled from files (`resources.py`, `context.py` `prompt()`); three prompt rules (no invention, refuse jailbreaks, stay professional); Mangum zip Lambda + API Gateway + S3 website + CloudFront; `USE_S3` switch for memory; `CORS_ORIGINS` precision; last-10-messages window; "Pay as you go, not the free CloudFront plan" trap | ADAPT | Two ideas transfer: (1) a **storage switch by environment variable** (`USE_S3` → local vs S3) is the same seam the plan proposes as `storage.py`; (2) S3 + CloudFront for static files fits Jana's audio clips **if** licensing allows (clips are cut from purchased course video and must not be published, AGENTS.md: never commit `data/`; a public CDN is worse). The prompt-only jailbreak rule is weaker than Jana's code checks (see Q9). |
| `week2/day3.md` | Bedrock Converse API; Nova micro/lite/pro tiers; cross-region inference profile ids (`global.amazon.nova-2-lite-v1:0`); CloudWatch metrics (invocations, latency, input/output tokens); Logs Insights duration query; dashboard; cost budget | ADAPT | Bedrock: REJECT as Jana's provider (decision on record: OpenAI SDK for compatible providers, Anthropic SDK for Claude; the plan picks DeepSeek). Adapt the observability: per-call latency and token counts are exactly what Jana's evals report, and should also be recorded for live calls (the plan's `model_call` event). Model tiering by task (micro for simple, pro for hard) maps onto Jana's three-tier routing. |
| `week2/day4.md` | Terraform: `versions.tf`/`variables.tf` (with validation)/`main.tf`/`outputs.tf`/`terraform.tfvars`/`prod.tfvars`; workspaces dev/test/prod; `name_prefix` + `common_tags`; private memory bucket with public access block; IAM role per Lambda; API Gateway throttling (burst 10, rate 5); optional custom domain with ACM in us-east-1; `deploy.sh`/`destroy.sh` that empty buckets first | ADAPT | Layout and habits transfer to a Jana `infra/` folder: variables with validation, tags, outputs consumed by the deploy script, throttling as a cost guard, destroy script. Adapt: one environment (or dev + prod at most), not three; Function URL instead of API Gateway (day5 shows it is free and streams). Course attaches `AmazonS3FullAccess`/`AmazonBedrockFullAccess` to the Lambda role: do not copy; scope to one bucket. |
| `week2/day5.md` | Remote state in S3 (versioned, encrypted, public access blocked) + DynamoDB lock; GitHub Actions with **OIDC** (`id-token: write`, `configure-aws-credentials`, no stored keys); trust policy that accepts both `sub` formats (before/after 15 Jul 2026); deploy on push to main + manual `workflow_dispatch`; destroy workflow with typed confirmation; CloudFront invalidation; Resource Explorer / Tag Editor sweep by `Project` tag; Cost Explorer review | ADAPT | OIDC instead of keys, typed-confirmation destroy, tag sweep and remote state are all worth taking. Adapt: the course workflow deploys **without running any tests**; Jana's workflow must run `npm run check` and the eval gate (`uv run -m evals gate`) before deploy, and deploy only on manual dispatch (Mahi's rule: never push or ship without his yes). The deploy role's policy list is broad (Lambda/S3/APIGW/CloudFront FullAccess + IAM write); scope it. |
| `week3/README.md` | Pointer to the `cyber` and `alex` repos | INFO | Content lives outside this repo; not reviewable here. The plan's "Aurora Serverless v2 as in production/ (alex)" depends on it (section 4). |
| `week4/README.md` | Pointer to `alex` guide 5 (database) | INFO | Same. |
| `finale/README.md` | Bedrock AgentCore: one-command container + ECR + IAM + runtime (`agentcore configure/launch/invoke`); Strands `Agent` with `@tool`; a todo-list planner agent ("looper"); Code Interpreter tool; AgentCore observability (sessions, traces) | REJECT | Jana has no agent framework by decision (every task is one structured call or one call retried with feedback). An agent that plans its own steps is the opposite of "the app decides what to study" by code. The traces idea is useful (see Q7) but Jana can log spans to its own event table. Also: this file says nothing about Lambda Web Adapter, pgvector or Terraform (section 4). |
| `finale/pyproject.toml` | uv project: bedrock-agentcore, starter toolkit, strands-agents, pydantic | INFO | Dependencies for the AgentCore demo only. |
| `finale/.python-version` | Pins 3.12 | INFO | Jana pins 3.13 (decision on record). |
| `finale/uv.lock` (skimmed) | Lockfile, 78 packages (includes `mcp`, OpenTelemetry) | INFO | Shows AgentCore pulls OpenTelemetry for its traces. Nothing to take. |
| `guides/01_intro.ipynb` | Table of contents for the guides | INFO | |
| `guides/02_command_line.ipynb` | Links to command-line briefings | INFO | |
| `guides/03_git_and_github.ipynb` | Links on git, pulling, PRs | INFO | |
| `guides/04_technical_foundations.ipynb` | ChatGPT vs API; `.env`; networking; client libraries; uv | HAVE | Jana uses uv and `.env` already. |
| `guides/05_notebooks.ipynb` | How notebooks and kernels work | INFO | Jana does not use notebooks. |
| `guides/06_python_foundations.ipynb` | Links on Python basics; NameErrors | INFO | |
| `guides/07_vibe_coding_and_debugging.ipynb` | Ask for short code; cross-check LLMs; build in small tested steps with tests written alongside | HAVE | Jana's `docs/PROCESS.md` and the 80% coverage gate already enforce small, tested steps. |
| `guides/08_debugging.ipynb` | Reproduce in 5-10 lines, simplify, then ask | HAVE | Same discipline as Jana's "break it on purpose" and plausible-lie bug notes. |
| `guides/09_ai_apis_and_ollama.ipynb` | The `openai` client is only an HTTP wrapper; one client with `base_url` reaches DeepSeek, Ollama, OpenRouter, Gemini; cost of agent loops; keep auto-refill off; chat models often beat reasoning models; small local models may struggle | HAVE | Exactly Jana's `agent/models.py` design (OpenAI SDK for Ollama/DeepSeek/OpenRouter) and its "reasoning off" decision. The cost warning supports a spend cap on DeepSeek (see Q9/cost). |
| `guides/10_intermediate_python.ipynb` | Comprehensions, generators (for streaming), Pydantic, decorators, Docker | INFO | Background. |
| `guides/11_async_python.ipynb` | `async`/`await`, `asyncio.gather` | INFO | Identical to `agents/guides/11`. Jana's routes are sync with one connection per request; nothing forces async. |
| `guides/12_starting_your_project.ipynb` | "Be a scientist": decide how success is measured, curate a dataset, test variants, then build; start small | HAVE | This is Jana's eval-first brief (Stage 1). Good support for not starting Stage 8 cloud work before the evals are done. |
| `guides/13_frontend.ipynb` | Links: HTML/CSS/JS, TS, React, Next.js, Tailwind | INFO | |
| `guides/14_docker_terraform.ipynb` | Links to Docker and Terraform briefings | INFO | |
| `assets/course.png`, `assets/finale.png` | Banner images (skipped) | INFO | |

## 3. Top learnings (ranked by value to Jana)

1. **Decide where the state lives before choosing compute.** The course's twin keeps memory
   behind one switch: `load_conversation`/`save_conversation` read `USE_S3` and go to local
   JSON or S3 (`week2/day2.md`, `server.py`). The stateless Lambda forced that seam. Jana's
   truth is a local SQLite `event` log, so every cloud option starts with the same question,
   and the answer decides cost more than the compute does. Goes in: a decision record in
   `docs/DECISIONS.md`, then a `backend/db.py` seam (the plan's `storage.py`). Serves: Stage 8;
   protects D2 (the event log is the product). Cost: a decision now, a migration later.
2. **One image runs locally and on Lambda: FastAPI serves the built SPA and the API, with the
   Lambda Web Adapter and a Function URL in `RESPONSE_STREAM` mode** (`week1/day5.md`:
   Dockerfile lines copying `/lambda-adapter` to `/opt/extensions/`, `PORT=8000`,
   `AWS_LWA_INVOKE_MODE=response_stream`; `api/server.py` mounting `StaticFiles` last). Jana
   already serves `backend/static/app/` from FastAPI, so the app needs no code change to run
   this way. No load balancer, scales to zero, about $0 a month plus ECR storage. Goes in: a
   root `Dockerfile` (multi-stage: `npm run build`, then uv install), built with
   `--platform linux/amd64` on the M5. Serves: Stage 8, friction removal. Cost: small, once
   the state question (1) is answered.
3. **Cost guards before resources, and a kill switch.** Budgets at $1/$5/$10 set before the
   first deploy; IAM user not root, MFA on root; **reserved concurrency 4** as a free ceiling
   and never provisioned concurrency; **Throttle** (concurrency 0) as the emergency stop;
   API throttling as variables (`api_throttle_burst_limit`, `api_throttle_rate_limit`);
   destroy scripts that empty buckets first; a `Project` tag swept with Resource Explorer
   (`week1/day5.md`, `week2/day4.md`, `week2/day5.md`); keep auto-refill off on model APIs
   (`guides/09`). For Jana, add a daily DeepSeek spend cap in code, since a public endpoint
   that calls a paid model is the real bill. Serves: Stage 8. Cost: an hour.
4. **CI/CD with OIDC, no stored keys, and a destroy that needs a typed confirmation**
   (`week2/day5.md`: `github-oidc.tf` trust policy accepting both `repo:owner/repo:*` and the
   post-15-July-2026 `repo:owner@*/repo@*:*`; `deploy.yml` with `id-token: write`;
   `destroy.yml` with `confirm` input). Adapt: the course deploys on every push to main and
   runs no tests first. Jana's workflow must run `npm run check` and `uv run -m evals gate`
   and deploy only on `workflow_dispatch` (Mahi's yes). Serves: Stage 8 ("hooks that stop
   changes silently breaking the evals"). Cost: half a day.
5. **Terraform habits** (`week2/day4.md` `main.tf`/`variables.tf`/`outputs.tf`; `week2/day5.md`
   `backend-setup.tf`): variables with `validation` blocks, `name_prefix` + `common_tags`,
   outputs read by the deploy script, a private bucket with a public access block, one IAM
   role per function, remote state in a versioned, encrypted, locked bucket. Adapt to one or
   two environments, not three, and scope the IAM policies the course leaves at `*FullAccess`.
   Goes in: `infra/`. Serves: Stage 8. Cost: a day.
6. **Measure live model calls the way the evals measure them.** CloudWatch per-model
   invocations, latency, input and output tokens, and a Logs Insights duration query
   (`week2/day3.md`). Jana records latency and tokens in eval runs only; logging a
   `model_call` event for every live call gives p50/p99 against the interactive budget (§7)
   and the production failures that should feed the eval set (Q1). Goes in:
   `backend/agent_service.py` + `events.py`. Serves: latency is a pedagogy bug; Stage 7.
   Cost: small.
7. **A cloud deployment changes the model.** Lambda cannot reach Ollama on the M5, so the
   deployed Jana answers with DeepSeek (or another API). The course picks the model by
   environment variable and by environment (`BEDROCK_MODEL_ID`; dev nova-micro, prod
   nova-lite in `terraform.tfvars`/`prod.tfvars`) but never re-tests after the swap. Jana
   needs a committed baseline for the cloud model before it serves a learner. Serves: Stage 1
   and 7. Cost: one paid eval run (Mahi's yes).
8. **Stream for perceived latency, but not German.** SSE through `StreamingResponse` and
   `EventSource`/`fetchEventSource` (`week1/day2.md`, `day3.md`). Jana may stream English-only
   explanation fields; German must wait for `lexicon.check`. Serves: retrieval attempt not
   broken by waiting. Cost: moderate (Jana has no streaming today).
9. **A dated "what changed since" list in the agent instructions** (`AGENTS.md`, "Changes since
   the videos were recorded"), so an agent checks drift before trusting its memory. Goes in:
   Jana's `AGENTS.md` (model tags, provider ids, Wortliste edition, Goethe format changes).
   Cost: minutes.
10. **If Jana ever has users: verify a signed token on the backend and key the log by its
    `sub`** (`week1/day3.md`: `ClerkConfig(jwks_url=...)`, `ClerkHTTPBearer`,
    `creds.decoded["sub"]`). And the cautionary half: the course's paywall is a client-side
    `<Show when={{plan}}>` only (`day3.part2.md`); a real gate is enforced on the server.
    Not to build now (non-goal); recorded so the event schema can be judged against it.
11. **"Be a scientist" before building infrastructure** (`guides/12_starting_your_project`):
    decide how success is measured, curate a dataset, compare variants. Supports doing the
    plan's Phase 6 last, after Stage 1 is closed.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

Claims that cite files in this slice:

| # | Plan claim (where) | Verdict | What the file says |
|---|---|---|---|
| 1 | §2 table: `production/AGENTS.md`, `week1/day5.md`, `week2/day2.md`, `week2/day4.md`, `finale/README.md` are the source for "Docker + Lambda Web Adapter + Function URL" | PARTLY CONFIRMED | LWA + Function URL + Docker are in `week1/day5.md` only. `week2/day2.md` uses a **zip** Lambda with **Mangum** behind **API Gateway**, not LWA. |
| 2 | Same row: "avoiding deprecated App Runner" | CONFIRMED, with a nuance | `AGENTS.md` and `day5.md`: App Runner is in maintenance mode and stopped accepting **new customers** on 30 April 2026; existing customers keep it. "Deprecated" is slightly strong. |
| 3 | Same row and Phase 6: ECS Express has "~$16+/month idle cost even with zero traffic" (`week1/day5.md`) | CONFIRMED | `day5.md`: "~$16/month minimum even when idle"; later "~$16-20/month" and "$20+/month for the load balancer alone"; does not scale to zero; needs a default VPC; leaves resources behind on delete. |
| 4 | Same row: "S3 + CloudFront for static/audio clips" | PARTLY CONFIRMED | `week2/day2.md` and `day4.md` put the **frontend** on an S3 website bucket with a **public-read bucket policy** behind CloudFront. Nothing in the slice covers audio, and copying this pattern for Jana's clips would publish audio cut from purchased course video (see section 5). Needs a private bucket with origin access control or signed URLs, or no clips in the cloud. |
| 5 | Same row: "Terraform (`infra/`)" | CONFIRMED for layout | `week2/day4.md` gives `versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, tfvars and workspaces. Its resources are zip Lambda + API Gateway + S3 + CloudFront; **no ECR, no container image Lambda, no Function URL** in any Terraform in the slice. |
| 6 | Same row: "AWS Budgets ($1/$5/$10)" | CONFIRMED, but not in Terraform | `week1/day5.md` creates the three budgets **by hand in the console**. The plan's Phase 6 puts them in `infra/` Terraform; a reasonable adaptation, not something the course does. |
| 7 | Same row: "GitHub Actions OIDC" | CONFIRMED, citation incomplete | It is in `week2/day5.md` (not in any file the row cites). |
| 8 | `finale/README.md` cited as a source for this architecture | WRONG | The finale is Bedrock AgentCore with Strands agents, a todo-list planner, Code Interpreter and AgentCore observability. It says nothing about LWA, Function URLs, S3/CloudFront, Terraform, budgets or OIDC. |
| 9 | Phase 6: "following `production/week1/day5.md` (April 2026 Lambda Container + Lambda Web Adapter standard)" and "response streaming ready" | CONFIRMED | `AWS_LWA_INVOKE_MODE=response_stream` in the Dockerfile and invoke mode `RESPONSE_STREAM` on the Function URL; Function URLs stream since November 2025 per the file. |
| 10 | Phase 6: "`production/week2/day4.md` (Terraform workspaces + S3/CloudFront)" | CONFIRMED | As above. |
| 11 | Phase 6 success criterion: the same container runs with `docker run -p 8000:8000` locally and on a Function URL, adapter at `/opt/extensions/lambda-adapter` | CONFIRMED | `day5.md` Part 4 Step 1 and Part 5: the adapter is inert outside the Lambda runtime. |
| 12 | Phase 6: `infra/` with "ECR, Lambda Function URL, S3 + CloudFront, SSM/Secrets placeholders, AWS Budgets" | UNSUPPORTED by the slice (design, not a citation error) | The course does ECR and the Function URL by console/CLI, secrets as plain Lambda env vars (Secrets Manager only listed under "Next Steps"), budgets by console. The plan's Terraform is new work, not a port. |
| 13 | Phase 6: `deploy.yml` "manual `workflow_dispatch` with post-July-2026 GitHub OIDC trust policy compatibility" | CONFIRMED (and stricter than the course) | `week2/day5.md` trust policy accepts both `sub` formats. The course workflow also deploys on push to main; the plan's manual-only trigger is the better choice for Jana. |
| 14 | §5 decision 3: "AWS Aurora Serverless v2 (`pgvector`) as in `production/` (`alex`)" | UNVERIFIABLE | `alex` is a separate repo; `production/` only links to it (`week3/README.md`, `week4/README.md`). Nothing in this slice mentions Aurora or pgvector. |
| 15 | Phase 6 rejection: "SQLite + local ChromaDB inside Lambda `/tmp`: ephemeral across cold starts and unsafe across concurrent instances" | UNVERIFIABLE in the slice (true by my own knowledge) | The slice never discusses `/tmp`; its stateless answer is S3 for memory (`week2/day2.md`). |
| 16 | Cross-slice, for the `agents/` reviewer: §2 and Phase 4 cite `agents/guides/09_ai_apis_and_ollama.ipynb` for `reasoning_effort="none"` and for "3-5x latency spikes and tool-call loops on 12B local models" | WRONG (as far as I could check) | I diffed the `agents/` copy against `production/guides/09`: neither contains `reasoning_effort` or any latency multiple (grep for "latency" in the `agents/` copy: 0 hits). The guide says small local models "may struggle", agents risk "getting into a loop", and "chat models often do better than reasoning models". The single-OpenAI-client claim is CONFIRMED. |

Where the slice argues for or against each phase:

- **Phase 1 (local/DeepSeek switch):** for. `guides/09` is the one-client, many-base-URLs
  pattern Jana already uses; `week2/day3`-`day4` select the model by env var and per
  environment. The slice adds one argument: a cloud deployment *forces* the API model, so
  Phase 1's baseline for `deepseek-chat` is a precondition for Phase 6, not optional.
- **Phase 2 (ChromaDB + bge-m3 + pgvector seam):** nothing on retrieval. Indirectly against
  Chroma: on Lambda a local Chroma cannot persist, so Phase 2 would build `ChromaStore` for
  local and `PgVectorStore` for cloud, two stores to keep equal; Jana's recorded decision
  (embeddings in SQLite, pgvector-shaped table) already avoids that.
- **Phase 3 (live Q&A store):** nothing. The twin's per-session JSON memory (`week2/day1`)
  is weaker than Jana's event log; nothing to learn.
- **Phase 4 (agentic RAG + RAG evals):** nothing on RAG. The telemetry part (`model_call`
  latency, tokens, spend) is supported by `week2/day3` observability. The finale's planner
  agent is the kind of loop Phase 4 rightly rejects.
- **Phase 5 (MCP server):** nothing (MCP appears only as a transitive dependency in
  `finale/uv.lock`).
- **Phase 6 (AWS):** strongly for the shape (one LWA container, Function URL, budgets,
  reserved concurrency, OIDC, Terraform). Against two parts of it: (a) the course's whole
  cost story is "$0 because Lambda scales to zero"; an always-on Postgres breaks that, so
  the database choice (Supabase free tier vs Aurora) is the cost decision, and Aurora is
  not evidenced in this slice; (b) a 10-30 s cold start on the first request
  (`day5.md` Part 7 Step 6) violates Jana's interactive budget for the first drill of a
  session. And on ordering, `guides/12` and the brief's stage gates put Phase 6 last.

## 5. Conflicts with Jana's recorded decisions and the brief's non-goals

1. **Accounts and payments** (brief non-goal) vs `week1/day3.md` (Clerk) and
   `day3.part2.md` (Clerk Billing). Not built. See "public product" below.
2. **No agent framework** (DECISIONS) vs `finale/README.md` (Strands, AgentCore). Rejected.
3. **Provider decision** (OpenAI SDK for compatible providers, Anthropic SDK for Claude) vs
   Bedrock everywhere from `week2/day3.md` on. Rejected for Jana.
4. **Vite + React** vs Next.js (both weeks). Rejected; the deployment pattern does not depend
   on Next.js, only on a built static folder.
5. **Python 3.13** vs the course's `python:3.12-slim` and Lambda 3.12 images. Trivial: use a
   3.13 base image (the adapter does not care).
6. **Never show unvalidated German** vs token streaming as taught. Stream English only.
7. **Never push or ship without Mahi's yes; never weaken the gate** vs `deploy.yml` deploying
   on every push to main with no tests. Use manual dispatch and run checks + eval gate first.
8. **`data/` and course material are never published** (AGENTS.md) vs the course's public-read
   S3 website bucket, if the plan's "S3 + CloudFront for audio clips" copies it. The clips are
   cut from purchased course video. This is the sharpest conflict in the plan's Phase 6.
9. **Interactive budget, p99 under 200 ms** (§7) vs Lambda container cold starts of 10-30 s.
   Either accept for a demo deployment, measure and slim the image, or keep the study path
   local.
10. **The local model is Ollama on the M5** vs Lambda having no route to it. The deployed app
    is a different system under test; its model needs its own baseline (paid run, Mahi's yes).
11. **Least privilege** (implied by CODE_STANDARDS) vs the course's `IAMFullAccess` and
    `*FullAccess` policies on users, the Lambda role and the GitHub role. The course says so
    itself; Jana's `infra/` should scope to the one function, one bucket, one repo.

**Where `production/` helps decide "single learner" vs "public product".** The brief lists
accounts, multi-user and payments as non-goals; `intent.md` (2 Sep) says the scope moved to a
public product. `production/` is the only slice that shows what "public" costs in practice:
identity is a third-party service plus JWT verification on every request (`week1/day3`), money
is another service plus a gate that must be enforced server-side (`day3.part2`), and abuse
control is throttling and a concurrency cap (`week1/day5`, `week2/day4`). None of these
strengthens a retention mechanism; each is a day of work and a dependency. What it does not
settle is the product question, but it sharpens the one decision that cannot wait: if Jana
might ever have a second learner, every `event` row needs a learner id (the token's `sub`).
Adding it to an append-only log later is a backfill of every past event; adding it now costs
one column that defaults to Mahi. Recommendation: keep the brief's non-goals for the build,
record in `docs/DECISIONS.md` whether the event schema carries a learner id, and treat any
deployment as a single-learner demo behind an API key (the plan's `X-API-Key`) until Mahi
changes the brief. The intent file says intent may change but not silently; the brief and
the intent disagree today, and that is for Mahi to reconcile, not for the deploy to decide.

Reviewer's own options, not from the course (flag as unverified suggestions): keep the
SQLite log on a single-writer volume (for example Lambda + EFS with reserved concurrency 1),
or replicate SQLite to S3; both keep the "one store" decision. Neither is in this slice.

## 6. Engineering judgement (Mahi's nine questions)

- **Q1 Model choice.** `guides/12` says evaluate on a curated dataset before choosing anything;
  `week2/day3` compares Nova tiers by feel and latency only, and `day4` gives prod a different
  model than dev with no regression test: a counterexample. For Jana: the deployed model is a
  model change; it needs a committed baseline and the gate, and live `model_call` failures
  should become candidate cases (`"verified": false`).
- **Q2 RAG vs fine-tuning.** Nothing in this slice beyond the twin putting all its context
  (facts, summary, LinkedIn PDF) straight into the prompt, which is "context first".
- **Q3 Long context vs RAG.** The twin sends the whole profile plus the last 10 (OpenAI) or
  last 50 (Bedrock) messages; a static prefix that could be cached, but neither caching nor a
  comparison is taught. For Jana: nothing new; its instruction files are already static,
  hashed prefixes.
- **Q4 Free-form testing.** Nothing in this slice (testing is manual: "test on the deployed
  URL"; `day5` lists tests only as a future enhancement). Jana's Stage 6 gets nothing here.
- **Q5 RAG debugging.** Nothing in this slice.
- **Q6 Skills vs sub-agents.** Nothing in this slice. (`AGENTS.md` is one agent with a
  read-the-days-in-order protocol; the finale is one agent with tools.)
- **Q7 Latency.** Cold start 10-30 s on the first request, then sub-second; provisioned
  concurrency removes it but costs when idle; more Lambda memory means more CPU; Logs
  Insights `stats avg/min/max(@duration)`; smaller model tiers answer faster; streaming via
  `RESPONSE_STREAM` improves perceived latency. For Jana: measure cold start of the real
  image before deploying; the exercise bank already replaces generation with a cached read
  (the "replace LLM calls with code" principle); streaming only for English.
- **Q8 Single vs multi-agent.** This slice shows only single agents (the twin, the finale's
  one Strands agent); multi-agent lives in the external `alex` repo. Consistent with Jana's
  single-call design.
- **Q9 Security.** Mixed. In code: JWT verified on every request (`day3`), exact CORS origins,
  private memory bucket with public access block, OIDC with no long-lived keys, reserved
  concurrency against bots, minimal JWT leeway. In prompt only: the twin's "do not allow a
  jailbreak" rule (`week2/day2` `context.py`), which is weaker than a code check. Broad IAM
  throughout, acknowledged as course convenience. Client-side-only plan gate. No red-teaming.
  For Jana: enforce access in a FastAPI dependency, keep `lexicon.check` and the grader as
  the deterministic gates, scope IAM, cap paid-model spend in code.
