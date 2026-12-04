# 5. The agent layer

`agent/` is every model call: the clients, the output schemas, the instructions, the
structured-call loop and a stub for tests. It imports nothing from `backend/`. The
backend reaches it through one door, `backend/agent_service.py`.

## 5.1 Files

| File | Holds |
|---|---|
| `models.py` | `Generation`, the `ModelClient` protocol, `OpenAICompatible`, `AnthropicClient`, `Fallback`, provider table, `client_for`, `authoring_client`, `local_client`, `load_dotenv` |
| `structured.py` | `Prompt`, `Answer`, `ask`, `ask_german`, `parse`, `german_strings`, `STRUCTURAL_KEYS` (chapter 4) |
| `schemas.py` | Pydantic models for every output: `NpcLine`, `LearnerLine`, `GrammarError`, `CorrectionResult`, `GrammarExplanation`, `SentenceExplanation`, `TutorTurn`, `SchreibenGrade`, `SprechenGrade`, `JsonObject` |
| `instructions.py` + `instructions/*.md` | Prompts as files: `correction`, `explain_sentence`, `grammar`, `npc`, `render`, `schreiben`, `sprechen`, `tutor` |
| `tasks.py` | One function per task: `npc_line`, `learner_line`, `correct`, `explain_grammar`, `explain_sentence`, `tutor_turn`, `grade_schreiben`, `grade_sprechen`, `write_exercise`, `label_words` |
| `embeddings.py` | `embed(texts)`: unit-length vectors from `nomic-embed-text` via Ollama |
| `stub.py` | `StubModel`: queued replies, records every call |

## 5.2 One contract for every provider

```python
@dataclass
class Generation:
    text: str
    model: str
    provider: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.text)


class ModelClient(Protocol):
    name: str

    def complete(
        self, messages, *, json_schema=None, temperature=0.4, max_tokens=600
    ) -> Generation: ...
```

Everything above this line (`ask`, `ask_german`, the eval runner, the stub) depends only
on the protocol. That is what makes four providers, a fallback chain and a test stub
interchangeable. It is the Adapter pattern, and the protocol is the port.

A `Generation` is the whole record of a call: what came back, which model and provider,
how long, how many tokens, and whether it failed. **It is created for every call and then
thrown away.** That is the gap Phase 2 closes: one `model_call` row per `Generation`.

## 5.3 The providers

```python
PROVIDERS = {
    "ollama": Provider(
        "ollama",
        "http://localhost:11434/v1",
        None,
        "JANA_LOCAL_MODEL",
        "gemma4:12b-mlx",
        json_schema=True,
        timeout_s=90,
        request=(("reasoning_effort", "none"),),
    ),
    "deepseek": Provider(
        ...,
        "https://api.deepseek.com",
        "DEEPSEEK_API_KEY",
        ...,
        "deepseek-chat",
        json_schema=False,
        timeout_s=60,
    ),
    "openrouter": Provider(
        ...,
        "https://openrouter.ai/api/v1",
        "OPENROUTER_API_KEY",
        ...,
        "openrouter/auto",
        json_schema=True,
        timeout_s=60,
    ),
}
ANTHROPIC_DEFAULT_MODEL = "claude-opus-5-5"
REMOTE_PREFERENCE = ("anthropic", "openrouter", "deepseek")
```

- **Three providers through one adapter.** Ollama, DeepSeek and OpenRouter all speak the
  OpenAI chat-completions protocol, so `OpenAICompatible` is one class and adding a
  provider is a row.
- **Claude through its own SDK.** `AnthropicClient` uses `anthropic.Anthropic`, puts
  system messages in `system`, sends the schema as `output_config.format`
  (`json_schema`), and sets `effort: "low"` because one sentence of correction is not hard
  reasoning and a learner's turn must be fast. It maps `stop_reason` into errors:
  `refusal`, `max_tokens` ("cut off at max_tokens"), or empty. It does not send
  temperature: current Claude models reject sampling parameters.
- **Why not an OpenAI-compatible shim for Claude too?** Because the native features
  (structured output, effort, stop reasons, prompt caching) are where the value is, and a
  shim hides them. Decision recorded in `docs/DECISIONS.md`.
- **The Ollama quirk worth telling:** Ollama's OpenAI endpoint lets gemma reason by
  default, and the hidden reasoning spent the whole 800-token budget and cut the JSON off
  mid-object. `reasoning_effort: "none"` fixed it and made calls 8x faster. That is a
  production lesson: a provider default silently changed the cost and correctness of
  every call. The plan adds canary tests for each such quirk (Phase 13).
- **Timeouts:** 90 s local, 60 s remote, one SDK retry.

## 5.4 Routing: the fallback chain

```python
def authoring_client() -> ModelClient:
    """For German the learner learns from: strongest remote first, local last."""
    return Fallback([client_for(n) for n in configured_remotes()] + [client_for("ollama")])


def local_client() -> ModelClient:
    """For English explanation and offline jobs, where a local model is enough."""
    return client_for("ollama")
```

`Fallback.complete` tries each client in order and returns the first success, or the last
failure.

The principle, from the module docstring: **routing follows who can detect the error.**
German the learner learns *from* goes to the strongest model first, because a beginner
cannot audit it. English explanations can run locally, because the learner can tell when
English is nonsense.

### What is wrong with the routing (own these)

1. **The evaluated model is not the served model.** The baseline measured
   `gemma4:12b-mlx`. The app's authoring chain starts at Claude whenever its key is set.
   So the 45 of 50 says nothing about what the learner actually gets. Plan, Phase 3.
2. **The fallback hides which model answered.** Each call in an `ask_german` retry loop
   goes through the chain independently, so attempt 1 may be Claude and attempt 2 Ollama.
   The `Generation` says which provider answered, but nothing records it, and the earlier
   failures in the chain are discarded (`Fallback` returns only the last). A Claude outage
   would silently turn every story line into a local-model line, and nothing would show
   it.
3. **No circuit breaker.** If the first provider is down, every call waits for its
   timeout (up to 60 s) before falling back. A breaker (skip a provider for N minutes
   after M consecutive failures) is the standard fix.
4. **No cost guard.** There is no budget, no per-day cap, no price table. Phase 2 adds a
   dated price table and cost per call; Phase 3 adds a spend estimate that refuses a paid
   eval run over a cap.
5. **Every task uses `authoring()`.** All ten task functions in `agent_service` call
   `authoring()`, English explanations and offline word labelling included; `local()` is
   used only to report the local model's name in `health()`. So the "English can run
   locally" principle is stated in the docstring and not applied, and every explanation
   is a paid remote call when a key is set.

## 5.5 Instructions as files

```python
@dataclass(frozen=True)
class Instruction:
    name: str
    template: str

    @property
    def sha(self) -> str:
        return hashlib.sha256(self.template.encode()).hexdigest()[:12]

    def render(self, **values) -> str:
        return Template(self.template).substitute(values).strip()
```

Prompts live in `agent/instructions/*.md`, loaded once (`@cache`) and hashed. The eval
harness records the hash beside every score, "so a number always says which wording
produced it". This is "the prompt is versioned configuration": a prompt change is a
diff, reviewable and attributable.

The correction prompt, `instructions/correction.md`, is short and goal-shaped rather than
step-shaped. Its key line: "A correct sentence is a real answer: say so with `has_error`
false, no errors, and the input as the corrected sentence. Flagging a correct sentence
teaches him something false." The taxonomy is substituted in as `$rules` from
`context/grammar_rules.toml`.

**Two weaknesses:**

- The hash covers the template, not the rendered prompt. The taxonomy is substituted at
  render time, so a taxonomy change alters the prompt without changing the instruction
  hash. The report records the case file hash but not a taxonomy hash. Phase 3 adds a
  check that refuses a baseline whose instruction or taxonomy hash differs from the
  files.
- The exercise, exam-task and grammar-drill prompts are still inline strings in
  `backend/modules.py`, `teile.py` and `grammar.py`, and they script steps rather than
  describing the goal. They return free-form `JsonObject`, not a schema. Phase 7 moves
  them.

## 5.6 Schemas

Every output has a Pydantic model; "free text is never parsed with a regex". The one that
matters most for the evals:

```python
class GrammarError(BaseModel):
    span: str  # exact substring of the input that is wrong
    correction: str
    rule_id: str  # an id from the taxonomy
    explanation: str  # short, in English, at learner level


class CorrectionResult(BaseModel):
    has_error: bool
    errors: list[GrammarError]
    corrected_sentence: str
```

**Weaknesses worth naming:**

- `rule_id` is a plain `str`. The schema could constrain it to the taxonomy's ids (a
  `Literal` or an enum built from `context.rule_ids()`), so a made-up id is a schema
  failure rather than a wrong answer. With enforced JSON schema on Ollama, OpenRouter and
  Claude, the provider would never even emit an invalid id.
- `has_error` and `errors` can disagree (`has_error: true`, `errors: []`). A model
  validator would catch it.
- The verdict comes before the reasoning. For models that generate left to right,
  putting `errors` (with explanations) before `has_error` and `corrected_sentence` may
  improve accuracy. The plan makes that an experiment for Mahi, measured at k=5
  (Phase 7), rather than a change on faith.

## 5.7 The door: `backend/agent_service.py`

```python
_clients: dict[str, ModelClient] = {}

def use(client):           # tests: route every task to a stub
def authoring():           # lazy; reads .env on first use only
def local():
def syllabus_check(conn) -> Checker:      # lexicon.check bound to this learner's lexicon
def npc_line(conn, scene, history):       # ask_german with the check
def learner_line(conn, **scene):
def tutor_turn(conn, targets, conversation):
def write_exercise(conn, instruction, contract, german_keys):
def correct(sentence):
def explain_grammar(german), explain_sentence(german)
def grade_schreiben(conn, text, teil), grade_sprechen(...)
def label_words(...)                       # offline lexicography; returns {} on failure (known issue)
def health()
```

Why one door: every German-producing task gets the syllabus check built from the
learner's database, in one place. A generator that called a model another way "would be a
generator whose German nobody checked." Tests swap the clients with `use(StubModel(...))`,
and `.env` is read only when a real client is first built, so no test can reach a real
provider by accident (the plan adds an autouse fixture that unsets every key, to make
that a guarantee rather than a habit).

## 5.8 The stub and how the agent layer is tested

`StubModel` answers with queued replies in order (a dict sent as JSON, a raw string, or
a `Generation` with an error to simulate a failure) and records every message list it
received. An empty queue answers as a failed call. So tests can assert:

- a malformed reply leads to a retry with the parse error named;
- a reply with off-syllabus words leads to a retry naming those words;
- three failures give `Answer(output=None, error=..., rejected=[...])`;
- what the model was asked (the system prompt includes the schema and the taxonomy).

Every one of the 265 tests runs on a temporary database, the stub, and no embedder; none
needs the 110 GB corpus or a network.

## 5.9 Embeddings

`agent/embeddings.embed(texts)` calls Ollama's OpenAI-compatible embeddings endpoint
with `nomic-embed-text` and returns unit-length float32 vectors (so a dot product is the
cosine). It returns `None` only when the server is unreachable; any other error (a model
never pulled) is raised, because that is a fault to fix, not a condition to tolerate. It
builds a new client per call (cheap, but wasteful). Chapter 6 covers search.

## 5.10 Questions an interviewer may ask here

- *Why not LangChain or an agent framework?* Each task is one structured call with a
  deterministic check and at most two retries. The loop is twenty lines and the check and
  retry are the parts I need to see and test. A framework is worth it when the model
  chooses tools or steps; nothing here does.
- *How do you switch models safely?* Today: change an environment variable, which is
  exactly the unsafe way. The plan: a model change lands only through the eval gate, run
  on the model actually served, with the run recorded against the instruction and
  taxonomy hashes (Phases 3 and 12).
- *How do you handle provider outages?* A fallback chain, in preference order. Missing:
  a circuit breaker, and any record of which provider answered.
- *Structured output: provider-enforced or validated after?* Both. The provider enforces
  the schema where it can (Ollama, OpenRouter, Claude), and Pydantic validates every
  reply anyway, because DeepSeek cannot enforce it and because a provider's enforcement
  is a feature I don't control.
- *Where would prompt caching help?* The system prompt (instruction + schema + taxonomy)
  is static per task and comes first, which is the shape caching wants. Phase 10 checks
  cached-token counts to confirm hits; nothing measures it today.
