# Ledger: llm_engineering weeks 5 to 8 (course files only)

Reviewer slice: `llm_engineering/week5/`, `week6/`, `week7/`, `week8/`, excluding every
`community-contributions` folder (the folder is spelled with a hyphen in this repo).
Read only. Nothing in the course repo was run, edited or checked out. Notebooks were read
by extracting cell sources (markdown and code) with a scratchpad script; stored cell
outputs were not read.

## 1. Coverage

| Folder | Files | Read in full | Skimmed | Skipped |
|---|---|---|---|---|
| week5 | 90 | 15 | 3 | 72 |
| week6 | 18 | 15 | 2 | 1 |
| week7 | 8 | 8 | 0 | 0 |
| week8 | 29 | 28 | 1 | 0 |
| **Total** | **145** | **66** | **6** | **73** |

- **Skimmed**: `week5/evaluation/tests.jsonl` (first 8 rows plus a category count of all
  150 rows), `week5/knowledge-base/products/Carllm.md` and
  `contracts/Contract with Roadway Insurance Inc. for Carllm.md` (first 2.5 KB each),
  `week6/human_in.csv` and `human_out.csv` (head plus line count), `week8/memory.json`
  (head plus entry count).
- **Skipped**: 72 of the 76 `week5/knowledge-base/` files. They are fictional company
  documents for "Insurellm" (4 company, 32 contracts, 32 employee HR records, 8 products),
  sample data for the RAG exercise. I read `company/about.md` and
  `employees/Maxine Thompson.md` in full and two more in part; the rest are the same
  shape and teach nothing architectural. `week6/jsonl/.gitkeep` is empty.
- **True duplicates (verified with `diff`)**: `week6/pricer/evaluator.py`,
  `week7/pricer/evaluator.py` and `week8/agents/evaluator.py` are byte-identical;
  `week6/pricer/items.py` and `week8/agents/items.py` are byte-identical.
  `week8/pricer_service.py` and `pricer_ephemeral.py` differ only in the Modal app name.
  The three `results.ipynb` files are one cumulative leaderboard growing week by week.
- **Not in the repo**: the week 7 QLoRA training and evaluation code lives in Google
  Colab notebooks that `week7/day1`, `day3 and 4` and `day5` only link to. Anything about
  how the fine-tune was trained is UNVERIFIABLE from this slice.

## 2. Per-file table

### week5: RAG (Insurellm knowledge worker)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| week5/day1.ipynb | Brute-force "RAG": dict lookup of documents by a word in the question, stuffed into the system prompt | INFO | Motivates retrieval; Jana's `lexicon`/`item` lookups already do exact-key context |
| week5/day2.ipynb | LangChain loaders, `RecursiveCharacterTextSplitter` (1000/200), embeddings into Chroma, t-SNE plot of vectors | INFO | Chunking prose documents; Jana's units (item, sentence, story turn) are already atomic, so no chunker is needed |
| week5/day3.ipynb | LangChain retriever + LLM in 5 lines; note that temperature 0 is not reproducibility without a seed | ADAPT | Jana sets no seed anywhere (`agent/structured.py`, `evals/runner.py`); k=5 measures variance on purpose, but the run record should say whether a seed was set |
| week5/day4.ipynb | Loads the test set and runs retrieval eval and LLM-judge answer eval on one example | ADOPT | Eval retrieval separately from answering; goes in a future `evals/retrieval.py` |
| week5/day5.ipynb | "Pro" RAG without LangChain: LLM chunking with headline/summary/original, `PersistentClient`, LLM rerank, query rewrite | ADAPT | See `pro_implementation/` rows; Jana's `memory.remember(meaning=...)` already separates embedded text from shown text |
| week5/app.py | Gradio chat that shows the retrieved context with its source beside the answer | ADAPT | Showing sources is the "honest progress / visible competence" idea; Jana could show "from your story, day 12" with a hit, not a debug panel |
| week5/implementation/ingest.py | LangChain `DirectoryLoader`, splitter 500/200, `Chroma.from_documents`, `delete_collection` rebuild | REJECT | LangChain and a second store: decisions on record ("No agent framework", "Embeddings in SQLite") |
| week5/implementation/answer.py | Basic RAG; follow-ups handled by concatenating all prior user turns into the query (`combined_question`) | REJECT | Naive history concatenation drifts retrieval; Jana should rewrite instead (see pro answer.py) |
| week5/pro_implementation/ingest.py | `Chunk(headline, summary, original_text)` produced by an LLM per document, `PersistentClient`, drop-and-rebuild collection, `Pool(3)`, unbounded `tenacity` retry | ADAPT | Enrich what is embedded, not what is shown: for a past question embed "rule + gloss + learner text" but display only validated text. No LLM call per write (latency, unvalidated German) |
| week5/pro_implementation/answer.py | `rewrite_query` from history, two retrievals (original + rewritten, same collection), `merge_chunks` dedupe, LLM `rerank`, `FINAL_K=10` | ADAPT | Query rewriting for follow-ups is worth it for the tutor's "what did I ask about dative?" path; LLM rerank is two extra model calls before the answer, which the intent treats as a pedagogy bug. Measure with retrieval evals first |
| week5/evaluation/eval.py | `RetrievalEval` (MRR, nDCG, keyword coverage by substring), `AnswerEval` LLM judge with reference answer and anchored 1-5 rubric | ADAPT | Metrics fit Jana's Stage 6/retrieval eval, but substring relevance breaks on German inflection; use `ref_id` ground truth or lemma matching |
| week5/evaluation/test.py | `TestQuestion(question, keywords, reference_answer, category)` loaded from JSONL | HAVE | `evals/cases.py` with `rule_id`, `key_points`, `verified`; Jana's case format is stricter |
| week5/evaluation/tests.jsonl | 150 cases across 7 categories (direct_fact 70, temporal 20, spanning 20, comparative/numerical/relationship/holistic 10 each) | ADAPT | Category spread is a coverage design: Jana's retrieval cases should span "same rule", "same word", "same scene", "cross-language query" |
| week5/evaluator.py | Gradio dashboard: averages with green/amber/red thresholds (MRR 0.9/0.75, answer 4.5/4.0) and per-category bar charts | ADAPT | Per-category breakdown = Jana's `by_rule`; thresholds without a confidence interval are the weak part (see learning 4) |
| week5/knowledge-base/company/about.md | Sample company history; source of several test answers (founded 2015, 32 employees) | INFO | Sample data |
| week5/knowledge-base/employees/Maxine Thompson.md | Sample HR record; answer to the IIOTY test question | INFO | Sample data |
| week5/knowledge-base/products/*.md (8), contracts/*.md (32), employees/*.md (31 more), company/*.md (3 more) | Fictional Insurellm documents in four types; type becomes metadata | INFO | Grouped: sample data, 2 read in part, 72 skipped |

### week6: data curation, baselines, frontier models ("The Price is Right")

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| week6/day1.ipynb | Data curation: parse, filter by price/length, dedupe by title and text, reweight the distribution, fixed seeds, train/val/test split | ADAPT | Curation is where quality comes from; for Jana this is case curation: dedupe near-identical eval cases, balance `rule_id` and `has_error` |
| week6/day2.ipynb | LLM rewrites each item into a fixed format; cost per call printed; Groq batch API for 800k items; Ollama as a free alternative | ADAPT | Offline batch generation with cost tracking fits bank pre-generation; Jana's bank already removes generation from the hot path |
| week6/day3.ipynb | Baselines before models: random, constant mean, linear regression, bag of words, random forest, XGBoost, each through one `evaluate()` | ADOPT | Jana's report has one model baseline (gemma 45/50) and no trivial baselines; add "flag nothing" and "echo input" rows in `evals/report.py` |
| week6/day4.ipynb | Human baseline (Ed priced 100 items via CSV round-trip), a small neural net, then six frontier models through the same tester | ADOPT | The CSV round-trip is a cheap labelling tool for Stage 6; the human row on the leaderboard is the template for Mahi's labels |
| week6/day5.ipynb | Fine-tuning gpt-4.1-nano via OpenAI (code uses 100 examples, markdown says Ed used 20,000); the leaderboard's fine-tuned score is worse than base (75.91 vs 62.51 error) | INFO | Evidence that small-data fine-tuning of a frontier model can hurt; Jana is far from needing it |
| week6/redemption_train.ipynb | Trains the deep residual network (about 4 h on an M1) | INFO | Course exercise |
| week6/redemption_run.ipynb | Loads trained weights and evaluates them | INFO | Course exercise |
| week6/results.ipynb | One bar chart: every approach, baselines included, on the same test set | ADOPT | Stage 7 local-vs-API report should be this chart plus Jana's per-rule breakdown |
| week6/human_in.csv | 100 test items exported for a human to price | INFO | Data for the human baseline |
| week6/human_out.csv | The same rows with Ed's guesses filled in | INFO | Data for the human baseline |
| week6/jsonl/.gitkeep | Empty placeholder | INFO | Skipped |
| week6/pricer/items.py | Pydantic `Item` with hub push/load of train/val/test splits | HAVE | `evals/cases.py`; Jana keeps cases in git as JSONL, which is right for 50 cases |
| week6/pricer/parser.py | Scrub text (drop part numbers, regex out SKU-like tokens), filter by length and price | INFO | Domain-specific cleaning |
| week6/pricer/loaders.py | `ItemLoader` loading HF datasets in parallel chunks with `ProcessPoolExecutor` | INFO | Not needed at Jana's scale |
| week6/pricer/preprocessor.py | `Preprocessor` wrapping LiteLLM; accumulates input/output tokens and `response_cost` per call | ADAPT | Jana already records latency and input/output tokens per attempt (`evals/runner.py`); cost per call is not recorded, which Stage 7 (local vs API) needs |
| week6/pricer/batch.py | `Batch` class: write JSONL, upload, submit, poll, apply output, pickle state for resume | REJECT | Batch API suits 800k offline items; Jana's generation is small and local (Ollama). Pickle state is fragile |
| week6/pricer/evaluator.py | `Tester`: parallel run, colour bands, scatter vs truth, running mean error with a 95% confidence band | ADOPT | The CI band is the thing Jana's report and gate lack (learning 4) |
| week6/pricer/deep_neural_network.py | Residual MLP over hashed bag-of-words, log-price target normalised, L1 loss, grad clipping, cosine LR | INFO | Classical deep learning; nothing for Jana |

### week7: fine-tuning an open model (QLoRA)

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| week7/day1.ipynb | Pointer to the QLoRA Colab | INFO | Code not in repo |
| week7/day2.ipynb | Token counting with the base model's tokenizer, truncation cutoff chosen from the histogram, prompt/completion pairs pushed to the hub | ADAPT | Measuring prompt length in the target model's tokens before choosing a cutoff applies to Jana's story context budget on gemma |
| week7/day3 and 4.ipynb | Pointer to the training Colab | INFO | UNVERIFIABLE locally |
| week7/day5.ipynb | Pointer to the eval Colab | INFO | UNVERIFIABLE locally |
| week7/results.ipynb | Leaderboard: base Llama 3.2 3B 4-bit 110.72, fine-tuned on 20k 65.40, on 800k 39.85, best frontier (GPT 5.1) 44.74 | INFO | Fine-tuning beat frontier only with 800k labelled examples on a narrow numeric task; Jana has 50 cases |
| week7/util.py | Variant `Tester` reading `prompt`/`completion` dicts, sequential, clears output | INFO | Same lesson as the week6 tester |
| week7/pricer/items.py | `Item.make_prompts` with tokenizer truncation; `push_prompts_to_hub` in SFT format | INFO | SFT data prep; not needed |
| week7/pricer/evaluator.py | Duplicate of week6 evaluator | INFO | Byte-identical duplicate |

### week8: the agent framework

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| week8/deal_agent_framework.py | `DealAgentFramework`: opens `chromadb.PersistentClient("products_vectorstore")`, lazy-inits `PlanningAgent`, memory = JSON list of `Opportunity`, appends the result each run | ADAPT | Memory as a plain structured log, not a vector store, is the right half; JSON-file memory without atomic write is not (Jana's `event` table is better) |
| week8/agents/agent.py | `Agent` base class: name and colour for logs, nothing else | REJECT | An "agent" here is a class with a log prefix; Jana's module boundaries already do this without the vocabulary |
| week8/agents/planning_agent.py | `PlanningAgent.plan`: scan, price top 5 in code, sort by discount, alert if above `DEAL_THRESHOLD = 50` | HAVE | Code-orchestrated workflow with a deterministic threshold = Jana's "the app decides" scheduler/session |
| week8/agents/autonomous_planning_agent.py | Same workflow as an LLM tool loop (3 tools, `while not done`, no step cap); a guard ignores a second notify | REJECT | Unbounded loop and model-chosen control flow; brief and DECISIONS keep orchestration in code. The idempotence guard on a side-effecting tool is the lesson worth keeping |
| week8/agents/scanner_agent.py | Structured outputs (`DealSelection`) with a post-filter `price > 0`; `test_scan()` returns fixed data | HAVE | `agent/structured.py` + `agent/stub.py` already do schema output and a test double |
| week8/agents/deals.py | Pydantic `Deal`/`DealSelection`/`Opportunity` with field descriptions as instructions; RSS scrape | HAVE | `agent/schemas.py` |
| week8/agents/frontier_agent.py | RAG for prediction: 5 nearest labelled neighbours with their prices put in the prompt (dynamic few-shot), seed 42 | ADAPT | Dynamic few-shot from Mahi's own verified corrections is the cheap alternative to fine-tuning; pool must exclude eval cases |
| week8/agents/ensemble_agent.py | Fixed-weight blend 0.8 frontier / 0.1 specialist / 0.1 NN (docstring says linear regression, code is constants) | REJECT | Ensembles of predictors do not fit a tutor that must state one correction; also a docstring/code mismatch of the plausible-lie kind |
| week8/agents/specialist_agent.py | Calls the fine-tuned model on Modal via `modal.Cls.from_name` | REJECT | Remote GPU inference; Jana is local-first |
| week8/agents/neural_network_agent.py | Wraps the week6 network for inference | INFO | Course exercise |
| week8/agents/messaging_agent.py | Pushover notification; Claude crafts the alert text | REJECT | Push notifications are loss-aversion/engagement mechanics the intent rules out |
| week8/agents/preprocessor.py | `Preprocessor` with model from `PRICER_PREPROCESSOR_MODEL`, default `ollama/llama3.2`, `api_base` set for Ollama | HAVE | One env var for local vs remote = Jana's `agent/models.py` provider switch |
| week8/agents/deep_neural_network.py | Inference-only network with training mean/std frozen as constants | INFO | Course exercise |
| week8/agents/items.py | Duplicate of week6 items.py | INFO | Byte-identical duplicate |
| week8/agents/evaluator.py | Duplicate of week6 evaluator | INFO | Byte-identical duplicate |
| week8/day1.ipynb | Modal: ephemeral vs deployed apps, secrets, cold start (about 30 s wake vs 2 s warm), `min_containers`, `scaledown_window` | INFO | Serverless cold start is the latency lesson for Phase 6 |
| week8/day2.ipynb | Chroma with 400k to 800k product vectors (markdown says 400k; the code loops over all of `train`, 800k in full mode) (all-MiniLM-L6-v2, 384-d), t-SNE, RAG pricer, ensemble | ADAPT | Chroma at 800k; Jana is at 8k to 40k. The dynamic few-shot result (RAG beats fine-tune) is the lesson |
| week8/day3.ipynb | Scanner via structured outputs; Pushover setup | INFO | Covered above |
| week8/day4.ipynb | Hand-built tool loop with fake tools first, then real ones | ADAPT | "Fake tools first" is how Jana's stub model works; the loop itself is rejected |
| week8/day5.ipynb | Gradio UI; `reset_memory`; pointer to an Agents SDK + MCP version in another repo | INFO | MCP version is not in this slice |
| week8/price_is_right.py | Gradio app streaming logs from a worker thread via a queue; re-runs every 300 s on a timer | INFO | Background run with streamed progress; Jana's prefetch covers the need |
| week8/hello.py | Modal hello world, EU region variant | INFO | Setup |
| week8/llama.py | Base Llama on a Modal T4 | INFO | Setup |
| week8/log_utils.py | ANSI colour to HTML span mapping | INFO | Cosmetic |
| week8/memory.json | Two saved `Opportunity` records | INFO | Sample state |
| week8/pricer_ephemeral.py | QLoRA adapter loaded with 4-bit nf4 per call | INFO | Loads the model on every call |
| week8/pricer_service.py | Same as ephemeral, deployable | INFO | Near-duplicate |
| week8/pricer_service2.py | `@modal.enter` loads once per container, HF cache on a Volume | ADAPT | Load once per process, not per request: applies to any Lambda in Phase 6 |
| week8/results.ipynb | Final leaderboard: GPT 5.1 + RAG 30.19, ensemble 29.9, fine-tuned 39.85 | ADOPT | Retrieval of labelled neighbours beat fine-tuning; the ensemble added 0.3. Template for Stage 7 |

## 3. Top learnings (ranked by value to Jana)

1. **Evaluate retrieval separately from the answer, before changing either.**
   `week5/evaluation/eval.py`: `evaluate_retrieval` (`calculate_mrr`, `calculate_ndcg`,
   keyword coverage) is scored with no model call; `evaluate_answer` (`AnswerEval`) is
   the judged part. `week5/day5.ipynb` says to pick "the best chunk size and encoder from
   yesterday", i.e. the encoder is chosen by the retrieval metric. **Jana**: a
   `evals/retrieval.py` with cases `{query, expected kind+ref_id}` in English, German and
   mixed, scored by MRR and recall@k against `ref_id`, not by substring (German
   inflection breaks `keyword in text`). Run it on `nomic-embed-text` before any move to
   bge-m3 or Chroma. **Serves** retrieval and encoding context; brief Stage 6/7 discipline.
   **Cost**: about a day plus Mahi writing 20 to 30 retrieval cases.
2. **Baselines before models, on one tester, in one chart.** `week6/day3.ipynb`
   (`random_pricer`, `constant_pricer`, linear, bag of words, random forest, XGBoost),
   `week6/day4.ipynb` (`human_pricer`), `week6/pricer/evaluator.py` (`Tester`,
   `evaluate`), `results.ipynb` in weeks 6 to 8. **Jana**: add trivial rows to
   `evals/report.py` ("flag nothing", "echo the input as the correction") so 45/50 has a
   floor; the `has_error: false` cases exist precisely so these baselines are informative.
   Stage 7's local-vs-API report is this leaderboard per `rule_id`. **Cost**: hours.
3. **A judge with a reference, an anchored rubric, and feedback before scores; then
   validate it, which the course does not do.** `AnswerEval` puts `feedback` first,
   scores accuracy/completeness/relevance separately on 1 to 5 with anchors ("any wrong
   answer must score 1", "acceptable would score 3", "only 5 if ALL information"), and
   passes the reference answer. Missing: no human labels, no agreement figure, the judge
   is `gpt-4.1-nano`, the same model as the generator in `implementation/answer.py`
   (self-preference risk), one sample, no bias tests. **Jana Stage 6**: split
   `key_points` coverage (code, lemma matching) from "states no false rule" (judge);
   collect Mahi's 100 labels by CSV round-trip as in `week6/day4.ipynb`
   (`human_in.csv` to `human_out.csv`); report agreement (Cohen's kappa) beside every
   judged number, as the brief already requires. **Cost**: 1 to 2 days plus labelling.
4. **Show the uncertainty of every metric.** `Tester.error_trend_chart` plots the running
   mean with a 95% confidence band and puts "Error: $X ± $Y" in the title. **Jana**:
   45/50 is 90% with a 95% Wilson interval of 79% to 96% (computed: 0.786 to 0.957). `evals/gate.py`
   fails a drop above `TOLERANCE = 0.05`, which is inside that noise; the gate will flap
   or miss real drops. Report a CI per measure in `evals/report.py` and size the gate
   from it (or from a paired comparison per case). **Serves** honest progress and the
   gate's credibility. **Cost**: hours. My statistics here are standard; Mahi should own
   the threshold since `scoring.py` is Mahi's.
5. **Retrieval of labelled neighbours beat fine-tuning; fine-tuning won only with 800k
   examples.** `week7/results.ipynb`: QLoRA Llama 3.2 3B 39.85 on 800k, 65.40 on 20k;
   `week6/results.ipynb`: fine-tuned gpt-4.1-nano 75.91 vs base 62.51;
   `week8/results.ipynb`: GPT 5.1 + 5 nearest priced neighbours (`FrontierAgent.find_similars`,
   `make_context`) 30.19. **Jana**: no fine-tuning (50 cases, 100 labels); if the
   correction prompt needs help, add dynamic few-shot from Mahi's verified past
   corrections in the `event` log, retrieved by `memory.search`, with eval cases excluded
   from the pool (else the eval is contaminated). **Serves** brief Stage 7; retrieval.
   **Cost**: a day, then measured against the baseline.
6. **Rewrite follow-up questions before retrieving; do not concatenate history.**
   `pro_implementation/answer.py` `rewrite_query(question, history)` versus
   `implementation/answer.py` `combined_question` (joins every prior user turn).
   **Jana**: for the tutor's "what did I get wrong about this last week?" path, one
   small rewrite call (or a code rule: resolve "this" to the current `rule_id`) before
   `memory.search`. Prefer the code rule; add the model call only if retrieval evals show
   misses. **Serves** retrieval. **Cost**: hours, plus one model call if used.
7. **Embed an enriched text, show the validated text.** `Chunk.as_result` embeds
   `headline + summary + original_text`. Jana already has the seam:
   `memory.remember(..., meaning=...)` embeds `meaning` and shows `text`. Use it to embed
   "rule_id gloss + English gloss + learner sentence" for past mistakes, so an English
   query finds a German sentence. Do it with code from the taxonomy, not an LLM summary
   per write (an LLM summary is unvalidated text and adds latency on every event).
   **Serves** encoding context. **Cost**: hours.
8. **Code-orchestrated workflow over an autonomous tool loop.** `PlanningAgent.plan`
   (fixed steps, `DEAL_THRESHOLD = 50` in code) versus `AutonomousPlanningAgent.plan`
   (`while not done` with no step limit, model chooses the order). The course builds
   both; only the first is predictable and testable. Jana's DECISIONS "No agent
   framework" and "the app decides" match the first. If Stage 8 ever adds a loop, cap
   the steps and make side-effecting tools idempotent, as `notify_user_of_deal` guards a
   second call. **Cost**: none now.
9. **Bound every retry.** `pro_implementation/ingest.py` and `answer.py` decorate calls
   with `@retry(wait=wait_exponential(min=10, max=240))` and no `stop`, so a persistent
   failure retries forever with waits up to 4 minutes; `rerank` indexes
   `chunks[i - 1]` on model-returned ids without validation (IndexError or silently
   dropped chunks). Jana's `ask_german` already caps at `MAX_RETRIES` and validates; keep
   any reranker to the same standard (validate the permutation, fall back to cosine
   order). **Cost**: none now; a rule for later.
10. **Load models once per process.** `week8/pricer_service2.py` `Pricer.setup` with
    `@modal.enter` and an HF cache volume versus `pricer_service.py` loading the model on
    every call; `day1.ipynb` records about 30 s cold versus 2 s warm. **Jana Phase 6**:
    any Lambda must hold clients and caches at module scope and the model path must not
    sit behind a cold start, because latency breaks the retrieval attempt. **Cost**:
    design note only.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

| Plan line | Claim | Verdict | What the file says |
|---|---|---|---|
| 56 | `week5/pro_implementation/ingest.py` uses `PersistentClient` and `Chunk` with `headline` + `summary` + `original_text` | CONFIRMED | `from chromadb import PersistentClient` (l.5); `class Chunk` with the three fields (l.34-50); `create_embeddings` uses `PersistentClient(path=DB_NAME)` |
| 56 | The same files give "ChromaDB with structured metadata (`kind`, `rule_id`, `cefr`, `day`, `provenance`) and Q&A summary enrichment" | WRONG (as attribution) | Metadata in `ingest.py` is only `{"source", "type"}`; in `week8/day2.ipynb` it is `{"category", "price"}`. Neither file enriches Q&A: `ingest.py` chunks whole documents in a batch with one LLM call per document, then `delete_collection` and rebuild with ids `"0".."n"`. The metadata schema and live Q&A use are the plan's own design |
| 56 | `week8/deal_agent_framework.py` uses ChromaDB | CONFIRMED | `import chromadb`; `chromadb.PersistentClient(path=self.DB)`, collection `"products"`. It only opens the collection and passes it to `PlanningAgent`; its memory is `memory.json`, not vectors |
| 57 | `week5/pro_implementation/answer.py` has `rewrite_query`, `merge_chunks`, `rerank`, `fetch_context` | CONFIRMED | All four exist (l.54, 90, 120, 138) |
| 57, 120, 194 | "Dual retrieval" meaning parallel search across two collections (`jana_qa_live` and `jana_knowledge`) | WRONG (as attribution) | `fetch_context` queries the **same** collection twice, once with the original question and once with the rewritten one (`fetch_context_unranked` x2), merges, LLM-reranks, keeps `FINAL_K = 10`. Two-collection search is the plan's extension |
| 120, 194 | "Relevance ordering", "reranks top-K to top-5" | PARTLY WRONG | Reranking is an LLM call (`rerank`, `RankOrder`), not a score sort; K is 20 per query and the final cut is 10, not 5. The plan should count it as two extra model calls (rewrite + rerank) before the answer, with unbounded retries |
| 58 | `week5/evaluation/eval.py` has `RetrievalEval: calculate_mrr, calculate_ndcg, keyword_coverage, AnswerEval` | PARTLY WRONG | `RetrievalEval` and `AnswerEval` are Pydantic result models; `calculate_mrr`, `calculate_dcg`, `calculate_ndcg`, `evaluate_retrieval`, `evaluate_answer` are module functions; `keyword_coverage` is a field of `RetrievalEval`, not a function. Also: `eval.py` imports `implementation.answer` (the basic LangChain RAG), so as shipped it evaluates the basic pipeline, not `pro_implementation` |
| 58, 196, 205 | The eval measures "MRR, nDCG@5, and keyword/rule coverage" | PARTLY WRONG | nDCG default is `k=10`. Relevance is "keyword is a substring of the chunk", and the ideal DCG is computed from the retrieved list only, so nDCG measures ordering within the top k, not recall against the corpus. For German, substring matching needs lemmatisation or `ref_id` ground truth |
| 58 | `week5/evaluator.py` is part of a "RAG Retrieval & Q&A Eval Suite ... before shipping retrieval changes" | PARTLY WRONG | `evaluator.py` is a Gradio dashboard with colour thresholds and per-category charts; there is no gate, baseline or regression check in the slice. The gate would be new (Jana's `evals/gate.py` is the right home) |
| 95, 115, 163, 165 | `chromadb.PersistentClient` is "used throughout `llm_engineering/week5` and `week8`" | CONFIRMED with nuance | Direct use in `week5/day5.ipynb`, `pro_implementation/*`, `week8/day2`, `day4`, `deal_agent_framework.py`; `week5/implementation/*`, `day2`, `day3` use `langchain_chroma.Chroma`. Scale: week5 is about a thousand chunks (Chroma as a teaching default), week8 is 400k to 800k vectors. The course never measures when Chroma becomes necessary, so this is not evidence for Jana at 8k to 40k |
| 149 | LiteLLM appears in `llm_engineering/week5` | CONFIRMED | `from litellm import completion` in `pro_implementation/*`, `evaluation/eval.py`; also `week6/pricer/preprocessor.py`, `week8/agents/messaging_agent.py` |
| 178 | Phase 3 pushes every live Q&A into `jana_qa_live` "with `ingest.py`'s headline + summary + original_text structure" | UNVERIFIABLE as a course pattern; flagged | The structure exists, but `ingest.py` is batch, whole-document, LLM-generated and drop-and-rebuild. Applied per event it means one model call per logged question, and an LLM summary is unvalidated text if ever shown |
| 193 | Phase 4 "applies the core patterns from ... `llm_engineering/week5`" as code-orchestrated retrieval | CONFIRMED | `week5` RAG is plain code orchestration; nothing in it is agentic. The word "agentic" in the phase title is not supported by week5 |

### The six phases against this slice

| Phase | This slice says |
|---|---|
| 1. DeepSeek/local switching | **For, and Jana has it.** `week8/agents/preprocessor.py` switches local/remote with one env var (`PRICER_PREPROCESSOR_MODEL`, default `ollama/llama3.2`). Jana's `agent/models.py` does the same via the OpenAI SDK base URL |
| 2. ChromaDB + bge-m3 | **Against the store change, neutral on the encoder.** Chroma appears at 800k vectors and as a default at about 1k; no measurement justifies it at 40k. The course chooses encoders by retrieval metrics (`week5/day4` then `day5`), so bge-m3 should win a retrieval eval on German and mixed queries first. The real cost in Jana is elsewhere: `memory._matrix` reads every vector row from SQLite and `vstack`s them on each `search`, so at 40k rows each query reads 120+ MB from disk. Cache the matrix in process and invalidate on write before considering a vector DB (measure first) |
| 3. Live Q&A vector store | **Mostly against as designed.** The slice has no live vector writes; `week8` memory is a JSON list used to avoid repeats (Jana's `bank.unseen`/`mark_seen` already does that). Logging Q&A to `event` and embedding via `memory.remember` covers it without a second store |
| 4. Agentic RAG + RAG evals | **For the evals (strongly), cautious on the pipeline.** Build retrieval evals first (learning 1); add rewrite and rerank only where they move MRR, because each is a model call in the learner's wait. Code orchestration, not an agent loop (learning 8) |
| 5. MCP server | **Nothing in this slice.** `week8/day5.ipynb` only points to another repo (tech2ai) for an Agents SDK + MCP version |
| 6. AWS | **Indirect caution.** Modal cold starts (about 30 s versus 2 s warm, `week8/day1.ipynb`) and `@modal.enter` load-once show the serverless latency trade-off; for a learner-facing path the intent counts that wait as a pedagogy bug |

## 5. Conflicts with Jana's recorded decisions or the brief's non-goals

- **"Embeddings in SQLite, searched by exact cosine"** (`docs/DECISIONS.md`). The slice
  does not argue for changing it. Chroma is used at 800k vectors (week8) and as a course
  default at about 1k (week5); the course offers no measurement at Jana's 8k to 40k.
  The decision's revisit trigger (past 100k vectors or concurrent writers) stands. The
  slice does argue for (a) measuring retrieval quality before swapping the encoder and
  (b) fixing the per-query full-table read in `memory._matrix`.
- **"No agent framework"**: the slice's LangChain code (`week5/implementation/`,
  `day2`, `day3`) is replaced in the same week by plain code (`day5`: "No LangChain! Just
  native for maximum flexibility"). The course agrees with Jana's decision.
- **LiteLLM** (rejected in DECISIONS): used across the slice for convenience; nothing
  here needs it that the OpenAI SDK with a base URL cannot do.
- **Intent: no loss-aversion or push engagement**: `MessagingAgent` push notifications
  and the 300 s timer in `price_is_right.py` are engagement mechanics; do not carry over.
- **Intent: never show unvalidated German**: LLM-written chunk summaries
  (`pro_implementation/ingest.py`) and LLM-written rewrites must never reach the learner;
  if used, only as embedding text.
- **Intent: latency is a pedagogy bug**: `fetch_context` makes two embedding calls and
  two LLM calls before answering, with retries that wait 10 to 240 s and never stop.
- **Brief Stage 6**: the course's judge is unvalidated; the brief is stricter (agreement
  with Mahi's labels before use). Keep the brief's rule.
- **Mahi owns cases and scoring**: retrieval cases and any change to gate tolerance
  (learning 4) are Mahi's to write and decide; drafts must carry `"verified": false`.

## 6. Engineering judgement (the nine questions)

- **Q1 Model choice.** The slice runs every model (and a human) through one `Tester` on
  one fixed test set and ranks them on one chart (`week6/day4.ipynb`,
  `results.ipynb`); leaderboard reputation does not decide. It has firm baselines
  (constant, linear) but no regression gate and no loop from production failures into
  the test set. Jana: has the product eval and a baseline file; add trivial baselines,
  CIs, and a path from logged tutor failures to draft (`verified: false`) cases.
- **Q2 RAG vs fine-tuning.** The clearest evidence in the course: frontier fine-tune on
  little data got worse (75.91 vs 62.51); open-model QLoRA beat frontier only with 800k
  examples (39.85); retrieval of 5 labelled neighbours beat the fine-tune (30.19). Jana:
  prompting plus dynamic few-shot from verified history first; fine-tuning is not
  justified at 50 cases.
- **Q3 Long context vs RAG.** Nothing in this slice measures it. `week5/day2` counts
  tokens for the whole knowledge base (the setup for "could we just stuff it all in?")
  but never runs the comparison; no prompt caching appears. Jana: compare "whole day's
  story in context" against retrieval on the tutor task with evals before choosing.
- **Q4 Free-form testing.** The slice has code checks (MRR, nDCG, coverage) and an LLM
  judge with a reference and anchored rubric, and a human baseline as a predictor
  (week6). It never calibrates the judge against human labels and never does error
  analysis beyond per-category averages. Jana's brief order (code, then judge validated
  against Mahi, then failure listing read by hand) is stricter; keep it.
- **Q5 RAG debugging.** The slice separates retrieval eval from answer eval, which is
  the retrieval-vs-generation split. Its "keyword coverage" is a crude context-recall
  proxy; there is no context-precision metric, and metadata (`type`, `category`) is
  stored but never used as a filter. Jana: filter by `kind` (already a parameter of
  `memory.search`) and add a `rule_id` filter before re-indexing or changing encoders.
- **Q6 Skills vs sub-agents.** Nothing in this slice about shared versus isolated
  context. Model tiering appears loosely: `gpt-5-mini` with `reasoning_effort="minimal"`
  for scanning, `gpt-5.1` for pricing and planning, Claude for message copy, a local
  Llama for preprocessing. Jana already tiers models by task.
- **Q7 Latency.** Little profiling; tqdm progress only. Concrete lessons: load models
  once per container (`pricer_service2.py`), cold vs warm (30 s vs 2 s), parallelise
  independent calls (`Pool`, `ThreadPoolExecutor`), and the pro RAG adds two model calls
  before the answer. No TTFT, streaming of answers, or prompt caching. Jana: replace the
  rerank/rewrite calls with code where a retrieval eval shows no loss.
- **Q8 Single vs multi-agent.** The "multi-agent" framework is one orchestrator calling
  workers in fixed code (`PlanningAgent`), plus an alternative where one LLM plans via
  tools (`AutonomousPlanningAgent`). No peer-to-peer. No eval shows the multi-agent
  version beats the single pipeline; the ensemble added 0.3 over RAG alone. Jana: stay
  single, code-orchestrated.
- **Q9 Security.** Mostly absent, and some anti-patterns: `requests.get` on URLs from an
  RSS feed and their HTML passed straight into the prompt (untrusted input not
  isolated); tool calls dispatched with `json.loads` and `**arguments` with no
  validation (`handle_tool_call`; `day4` even uses `globals().get(tool_name)`); a pickle
  state file. One good pattern: the second-notify guard in code, not in the prompt.
  Jana: validate every tool argument with Pydantic in code, never dispatch by name from
  `globals()`, treat scraped or learner text as data.

---
Note on the 45/50 interval: it treats the 50 cases as the sample (the k=5 repeats reduce
per-case noise but do not add cases). Note on memory._matrix: the per-query full read is
from reading `backend/memory.py` (`_matrix`, `search`); I did not time it (no running
allowed), so "measure first" applies.
