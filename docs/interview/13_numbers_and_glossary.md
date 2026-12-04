# 13. Numbers to know, and terms to define

## 13.1 The numbers

Re-check these against the files before an interview; they move.

**The system**

| Number | What | Source |
|---|---|---|
| 2,988 | Items (word senses) | live DB, session-start hook |
| 7,796 | Permitted word forms in the B1 lexicon | `lexicon.build` on the live DB |
| 4,938 | Real recorded clips for Hören | live DB |
| 7,914 | Embeddings (768-dim, `nomic-embed-text`) | live DB |
| 55 | Exercises in the bank | live DB |
| 105 | Events in the log | live DB |
| 50 | HTTP routes | `backend/web.py` |
| about 8,650 | Lines of Python in `backend/`, `agent/`, `evals/` top-level modules | `wc -l` |
| 15 | Goethe B1 Teile implemented (Lesen 5, Hören 4, Schreiben 3, Sprechen 3) | `teile.py`, `modules.py` |
| 60 | Story days in six acts of ten; a checkpoint every 5th day | `story.ARC`, `journey.ACTS` |

**The constants**

| Constant | Value | Meaning |
|---|---|---|
| `DESIRED_RETENTION` | 0.9 | FSRS target; interval = stability at this value |
| `DECAY`, `FACTOR` | -0.5, 19/81 | The power-law forgetting curve; R(S) = 0.9 |
| `MAX_INTERVAL_DAYS` | 365 | Interval cap |
| `NEW_PER_SESSION` | 15 | New items a day |
| `TARGET_ITEMS` | 40 | Items per session; reviews first |
| `NEW_REPS`, `REVIEW_REPS` | 2, 1 | Correct answers needed in a session |
| `MAX_ASKS_PER_ITEM` | 4 | A missed item can't eat the session |
| `REQUEUE_GAP` | 3 | Slots before re-testing a miss |
| `PROMOTION_STREAK` | 3 | Correct in a row to climb a rung |
| `TOLERATED_NEW_WORDS` | 1 | i+1 |
| `MAX_RETRIES` | 2 | Retries in `ask_german` (three calls in all) |
| `TURNS_PER_DAY` | 12 | About fifteen minutes |
| `REVIEW_OFFSETS` | 1, 3, 7, 16, 35 | Days after first meeting a word that the story brings it back |
| `TARGET_PER_SLOT` | 8 | Unseen exercises kept per (module, Teil) |
| `CLIP_MATCH_THRESHOLD` | 0.95 | Cosine needed to play a real recording |
| `TOLERANCE` (gate) | 0.05 | Allowed drop below baseline |
| Timeouts | 90 s local, 60 s remote | `agent/models.py` |

**The measurements**

| Number | What |
|---|---|
| 8 ms vs 11.7 s | Exercise from the bank vs generated |
| 8x | Speed-up from turning off Ollama's hidden reasoning |
| 45 of 50 | Baseline attempts passing: 10 cases x k=5, `gemma4:12b-mlx`, 3 December |
| 9 of 10 | The same baseline counted by case; 95% Wilson interval 60% to 98% |
| 1,249 ms | Baseline mean latency, local |
| 100% / 88% | Baseline schema validity / rule accuracy |
| 265 / 84.4% | Tests / coverage (floor 80%) |
| 36 to 8 of 75 | Wrong answers before and after moving a calculation into code (UnderCover payout lab) |

**FSRS worked example (default weights)**

| Step | Stability | Next interval |
|---|---|---|
| First review, Good | 3.17 | 3.2 days |
| Second, Good, on time | 11.13 | 11.1 days |
| Third, Good, on time | 35.21 | 35.2 days |
| Lapse at the third | 2.22 | 2.2 days |
| First review, Again | 0.40 | 0.4 days |
| Recall after 30 days at S = 11.1 | R = 0.78 | |

## 13.2 Glossary

**Product and pedagogy**

- **Goethe-Zertifikat B1**: the exam; four modules (Lesen, Hören, Schreiben, Sprechen),
  fifteen Teile.
- **CEFR**: the European framework of levels, A1 to C2. Jana covers up to B1.
- **Wortliste**: Goethe's official B1 word list; Jana's vocabulary spec. Never committed.
- **i+1** (Krashen): comprehensible input one step beyond the current level.
- **Pushed output** (Swain): producing language forces decisions recognition lets you
  skip.
- **Spacing, retrieval, encoding context, desirable difficulty**: the four retention
  mechanisms in the intent.
- **Rung**: the kind of retrieval an item is at: recognise, cued recall, production.
- **Recast**: showing the correct form at the moment of the error.

**Learner model**

- **Event sourcing**: storing state as an append-only log of facts, deriving current
  state by folding over it.
- **Projection / read model**: derived state (`item_state`).
- **Replay**: recomputing a projection from the log.
- **Compensating event**: a new event that amends an earlier one (what
  `grader_override` should be).
- **FSRS**: Free Spaced Repetition Scheduler; stability, difficulty, retrievability.
- **SM-2**: the older algorithm (Anki's original): one ease factor per card.
- **Retrievability R**: probability of recall now.
- **Stability S**: days until R falls to 90%.
- **Difficulty D**: 1 to 10, how hard the item is for this learner.
- **Calibration**: whether predicted probabilities come true at their stated rate.

**Evals**

- **Eval case**: an input with an answer key.
- **k**: runs per case.
- **pass^k**: share of cases that pass on all k runs.
- **Detection precision / recall**: of flagged sentences, how many had an error / of
  sentences with an error, how many were flagged.
- **False-alarm rate**: correct sentences flagged as wrong.
- **Wilson interval**: a confidence interval for a proportion that behaves well near 0
  and 1 and at small n.
- **Paired comparison / McNemar's test**: compare two systems on the same cases by
  counting the cases that flipped.
- **Held-out set**: cases never used for tuning, kept to measure overfitting.
- **Gate**: the check that fails a change that regresses against the baseline.
- **Baseline**: the committed score a change is compared against.
- **Trivial baselines**: "flag nothing", "echo the input"; a model must beat them.
- **LLM judge**: a model that grades another model's output; must be calibrated.
- **Cohen's kappa**: agreement between two raters corrected for chance.
- **Leakage**: test data reaching the prompt or the training set.

**Model layer**

- **Structured output**: the model returns JSON matching a schema, enforced by the
  provider or validated after.
- **Validation feedback loop**: retry with the reason the output failed.
- **Fallback chain**: providers tried in order.
- **Circuit breaker**: skip a failing provider for a while instead of waiting for its
  timeout every call.
- **TTFT**: time to first token. **TPS**: tokens per second.
- **Prompt caching**: the provider reuses the computation for an identical prompt
  prefix; cheaper and faster after the first call.
- **Effort**: Claude's control over how much reasoning a call uses.
- **`num_ctx`**: Ollama's context window setting.
- **Adapter / port**: the `ModelClient` protocol and its implementations.

**Retrieval**

- **Embedding**: a vector representing meaning; unit-length here, so dot product is
  cosine.
- **Exact vs approximate nearest neighbour**: brute force over all vectors vs an index
  (HNSW, IVF) that trades accuracy for speed at scale.
- **MRR**: mean reciprocal rank of the first correct result.
- **Recall@k**: share of queries whose correct result is in the top k.
- **Context precision / recall**: of retrieved context, how much is relevant / of the
  relevant context, how much was retrieved.
- **pgvector**: Postgres extension for vectors; Jana's migration path.
- **Reranker**: a second model that reorders retrieved results.
- **Lost in the middle**: models attend less to the middle of long contexts.

**Agents and security**

- **Workflow vs agent**: fixed code-orchestrated steps vs a model choosing its next step.
- **Orchestrator-worker**: one coordinator delegating bounded tasks.
- **MCP**: Model Context Protocol; tools (actions) and resources (context) exposed to a
  model client; stdio or HTTP transport.
- **Least privilege by construction**: a caller can only reach a closed list of
  functions; enforced in code.
- **Prompt injection**: untrusted text that tries to instruct the model.
- **Red-team set**: eval cases that attack the system.

**Jana-specific**

- **Plausible-lie bug**: a confident, well-formed, wrong output the learner cannot
  detect. The most expensive bug class here.
- **Structural keys**: JSON fields that hold English or structure, not German.
- **The door**: `backend/agent_service.py`, the one module that imports `agent`.
- **The bank**: persisted, embedded, validated exercises.
- **Provenance**: which provider (or template) wrote a line; shown to the learner.
- **Template fallback**: a fixed exercise served when generation fails.

## 13.3 One-page summary to read the morning of an interview

1. Jana: German tutor for one learner, Goethe B1. Code decides, the model writes words.
2. Event log is the truth; FSRS state is a projection; FSRS replaced Leitner with no
   migration.
3. Every generated German string passes a deterministic vocabulary check, retried with
   the failing words named; i+1 is one tolerated, surfaced new word.
4. One door to the models; four providers through two SDKs; strongest model first for
   German the learner learns from.
5. Evals for correction: cases, k=5, pass^k, code-graded, metadata on every run, gate on
   a baseline. Honest status: 9 of 10 unverified cases, interval 60 to 98 percent, wrong
   model measured.
6. Latency is a pedagogy bug: the bank (8 ms vs 11.7 s), the split story exchange,
   reasoning off.
7. Weakest points, owned: the proper-noun hole in the validator, no telemetry, the eval's
   real sample size.
8. The plan: stop losing work, instrument, make the evals trustworthy, type the
   contracts, plan the sixty days, then surfaces, then optimise from data.
