# 4. Keeping generated German safe

The intent's hardest rule: **never show unvalidated German.** "A subtly wrong sentence
taught confidently is negative retention: it must be unlearned later, at greater cost
than learning it right." A beginner cannot audit what they are shown. So the code does.

This chapter is the one to know best for any question about guardrails, hallucination,
or "how do you trust model output?"

## 4.1 The layers, in order

```
model reply (text)
   |
   v  1. parse: outermost {...}, json.loads, Pydantic model_validate      agent/structured.py: parse
   |     fail -> "That was not valid: <error>. Reply with the JSON only."  (retry)
   v  2. pick the German: every string outside STRUCTURAL_KEYS,           agent/structured.py: german_strings
   |     or a task-specific picker (_spoken, _tutor_german, ...)           agent/tasks.py
   v  3. check: lexicon.check(" ".join(german), lexicon)                  backend/lexicon.py: check
   |     fail -> "Too advanced: <words>. Rewrite with simple A1-A2 words." (retry)
   v  4. after MAX_RETRIES = 2 retries (3 calls): give up, return Answer(output=None,
   |     error="German outside the syllabus", rejected=[...words])
   v  5. the caller shows a failure or a template, never the rejected German
```

The chokepoint: every exercise, exam task and grammar drill is generated through
`backend/generation.generate`, which calls `agent_service.write_exercise` with the
syllabus check attached. The story and tutor go through `agent_service.npc_line`,
`learner_line` and `tutor_turn`, which attach the same check. `agent_service` is the only
module in `backend/` that imports `agent`.

## 4.2 `ask` and `ask_german` (`agent/structured.py`)

```python
MAX_RETRIES = 2


@dataclass
class Answer[T: BaseModel]:
    output: T | None
    generation: Generation  # text, model, provider, latency, tokens, error
    attempts: int = 1
    error: str | None = None
    rejected: list[str] = ...  # every word the check refused, across attempts
    coverage: float = 0.0  # share of words known
    new_words: list[str] = ...  # the one tolerated new word, to surface in the UI
```

`ask(client, prompt, schema)` is one call and one parse. `ask_german` adds the check and
the retry loop. Three design points to be able to explain:

1. **A failure is a value, not an exception.** `Generation.error` and `Answer.error`
   carry it. The reason, in the `Generation` docstring: "the eval harness counts failures
   and the app falls back on them; neither may lose one." An exception that escapes a
   handler as a 500 is a lost data point; a value is countable.
2. **Retry with the reason.** The retry is not a blind re-roll. The failed reply is
   appended as the assistant turn and the next user turn names what was wrong: the parse
   error, or the exact words outside the syllabus. This is the "validation feedback
   loop" pattern: the cheapest way to raise a first-try pass rate into a final pass rate.
3. **The schema goes in the prompt and, where the provider supports it, in the API.**
   `_messages` appends "Reply with one JSON object matching this schema: ..." to the
   system prompt. Ollama and OpenRouter also get `response_format: json_schema`; DeepSeek
   only supports "some JSON object", so there the prompt carries the schema and Pydantic
   does the enforcement; Claude gets `output_config.format`. The parse is defensive
   (outermost `{...}`) because providers without enforced schemas sometimes wrap JSON in
   prose or a code fence.

## 4.3 The vocabulary check (`backend/lexicon.py`)

### What it builds

`build(conn, max_level="B1")` returns a frozen set of permitted word forms, all folded
(NFC, lowercased):

- `FUNCTION_WORDS`: articles, pronouns, prepositions, conjunctions, auxiliaries and the
  highest-frequency adverbs. Structural, so always allowed.
- Every lemma in `item` at or below the level (and every part of a multi-word lemma, so a
  separable verb split in a main clause, "steht ... auf", is known).
- Every token in `syllabus_token` at or below the level.
- Every word in the human-authored `sentence` table. The docstring's reasoning: the
  structured parser only recognised nouns and verbs, so adjectives like `groß` and
  `schnell` were missing and correct German failed; "anything attested in a
  human-authored source is by definition inside the syllabus."

7,796 forms in the live database.

### How a word is judged known (`is_known`)

In order, any of:

1. The folded word, or the word with umlauts folded (`läuft → lauft`), is in the set.
2. **Inflected:** strip one of the common endings (`ern, est, end, en, em, er, es, st,
   te, et, n, e, s, t, r, m`) and the stem plus `""`, `e`, `en` or `n` is known. Stems
   under three letters are refused.
3. **Participle:** `ge-...-t`, `ge-...-en`, `ge-...-et` around a known stem, or `-iert`
   verbs (`telefoniert`).
4. **Compound:** the word, at least eight letters, splits into two known halves of at
   least four letters each (`Bahnhof` would need both `bahn` and `hof`).

The docstring calls this "a *permissive* crudeness: it can only let a real word through,
never invent one". That sentence is half true, and the half that is false is worth
knowing (4.5).

### `check(text, lexicon)`

```python
for index, word in enumerate(words):
    if is_known(word, lexicon):
        continue
    if word[0].isupper() and index > 0:  # "most likely a name"
        proper.append(word)
        continue
    unknown.append(word)
distinct = sorted(set(unknown))
ok = len(distinct) <= TOLERATED_NEW_WORDS  # = 1
```

### i+1 in one constant

`TOLERATED_NEW_WORDS = 1`. Zero would be the obvious choice and is the wrong one: "A
single unfamiliar word, understood from surrounding context, is precisely Krashen's i+1:
it is how vocabulary is actually acquired." So one new word is allowed **and surfaced**:
`Report.new_words` carries it to the UI, which labels it and shows its meaning. Two or
more and the passage "stops being comprehensible input and becomes noise", so it is
regenerated.

This is a good interview example of a pedagogical theory encoded as a single, testable
constant with its reason beside it.

## 4.4 Structural keys

Model output mixes German content with English scaffolding: `why`, `instruction_en`,
`explanation`, `answer`, `speaker`. Checking those against a German lexicon rejects the
exercise for containing English, which is what those fields are for. So
`STRUCTURAL_KEYS` lists the keys that are not German, and `german_strings` collects every
string outside them (strings of two characters or fewer are labels such as option
letters).

**The failure this caused, twice:** a new English field added to a generated shape and
not added to `STRUCTURAL_KEYS` made every generation fail the check, every time, and fall
back to a template. Nothing errored; the feature was "merely slow and repetitive". A 100%
silent fallback rate. The rule since: decide in the same edit whether a new field is
German or structure.

A key that is structure in most shapes but German in one is passed as `german_keys`:
`grammar.GERMAN_KEYS = {"answer"}`, because a grammar drill's answer is a German sentence
the learner is shown.

**The deeper problem with this design (say it if asked):** it is a deny-list. A German
field under a name that happens to be in the list (`answer`, `key`, `correct`,
`correction`) is not checked at all, silently. The safe shape is an allow-list: each
output schema declares which fields are German. That is exactly what moving the inline
exercise prompts to `agent/instructions/` with Pydantic schemas (Phase 7) enables, since
today `write_exercise` returns a free-form `JsonObject`.

## 4.5 What the check misses (two real holes, found 4 December)

### Hole 1: every unknown noun passes as a name

The proper-noun rule says: an unknown word that is capitalised and not the first word is
"most likely a name". But **German capitalises every noun.** So an off-syllabus noun
anywhere except the first word passes. Run on the live lexicon:

| Sentence | ok | unknown | treated as names |
|---|---|---|---|
| Ich habe einen Hund. | yes | none | none |
| Quantencomputer sind teuer. | yes | Quantencomputer | none |
| Ich habe einen Quantencomputer und eine Weltanschauung. | **yes** | **none** | Quantencomputer, Weltanschauung |
| Wir besprechen die Rechtsprechung und die Gewaltenteilung. | **yes** | **none** | Gewaltenteilung, Rechtsprechung |

The same noun is caught at the start of a sentence and passed in the middle. German text
is noun-heavy, so this is a large hole in the system's most important guarantee. It is
the plausible-lie bug class exactly: nothing errors, and the output looks validated.

The fix: names come from a list (the cast in `story.ARC` plus a first-name list), and
every other unknown capitalised word counts as unknown. That will raise false
rejections, which `.claude/rules/content-generation.md` says is the acceptable
direction: "Tune toward false rejections." It is now the first box of Phase 6 in the
plan, flagged as a candidate to move earlier.

**How to talk about it in an interview:** "While writing up the system I tested the
validator against adversarial sentences and found that it treated every mid-sentence
noun as a proper noun. That's the most dangerous kind of bug in this product: silent,
and it makes unvalidated German look validated. The fix is cheap; the lesson is that a
guardrail needs its own eval set of things it must reject, not just things it must
accept."

### Hole 2: it checks vocabulary, not forms

`Er gehte nach Hause.` and `Ich habe gegesst.` both pass, both through the suffix rule:
`gehte` strips `te` to `geh`, and `geh + en` (`gehen`) is known; `gegesst` strips `st` to
`gegess`, and `gegess + en` (`gegessen`) is known. Neither is a German word (the right forms are `ging` and `gegessen`; confidence
high). So "can only let a real word through" is false: the suffix stripping lets through
wrong forms of real words. The module docstring is honest about grammar ("Der Hund ist
gross passes") but not about forms.

What covers it today: German the learner learns from goes to the strongest remote model
first (Claude), on the theory that it makes form errors rarely. What would cover it
properly: a full-form list (every inflected form of every Wortliste lemma, generated
once and checked) or a morphological analyser. Both are measured options for Phase 6,
not defaults; spaCy's German model is the first candidate, and the decision is to be
recorded in `docs/DECISIONS.md` with measurements.

### Other limits

- **No grammar check at all.** Case, gender agreement, word order, verb position: none
  are checked. The correction model is the only grammar check, and it is evaluated on
  ten cases.
- **The docstring promises a monitor that does not exist.** "The pass rate is recorded
  per model, which turns the one-off model bake-off into a metric that runs continuously
  in production." Nothing records it. `Answer.rejected` and `Generated.rejected` carry the
  words, and nothing persists them. That is Phase 2's `model_call` table: one row per
  call, with the words the check rejected. Say this one before you are asked; it is the
  kind of gap an interviewer finds by reading a docstring.
- **`lexicon.build(conn)` runs per call.** It reads the whole syllabus from SQLite every
  time a story line is checked. A process-level cache keyed on the database's content
  version would make it free.
- **The retry message says "A1-A2 words only"** while the lexicon permits B1. Harmless
  (stricter than needed), but the prompt and the validator should say the same thing;
  this project has been burned before by the two disagreeing (`PERSONA` once told the
  model to put English glosses in the German field, which the validator then rejected on
  every call).

## 4.6 Where model German can still reach the learner unchecked

From `docs/STATUS.md`, known issues, and worth knowing because it shows the guarantee is
enforced per path, not globally:

- The tutor's `correction` and the story's correction notes mix German with English and
  are not checked.
- Ten grammar drills banked before answers were checked were validated without them.
- A German line with errors whose correction fails the check is shown as "Not yet
  checked" (correct behaviour), but is not logged as an attempt, so that retrieval signal
  is lost.

The architectural answer to "is it enforced everywhere?" is: **it is enforced at the
agent door for every generation path, but the guarantee is only as good as the per-task
picker that says which strings are German.** A type-level guarantee (a `GermanText` type
that can only be constructed by passing the check, and a response model that only accepts
`GermanText` in learner-facing German fields) would make it structural. That is a good
"what I'd do differently" answer.

## 4.7 The asymmetry, stated once

| Failure | Consequence | Verdict |
|---|---|---|
| The check rejects good German | A retry, then a template. Slower, duller | Acceptable |
| The check passes wrong German | The learner memorises an error and must unlearn it | Never acceptable |

The same asymmetry sets `audio.CLIP_MATCH_THRESHOLD = 0.95`: a real recording is played
only if its transcript is a near-exact match for the sentence; otherwise synthesis.
"When uncertain, degrade to the boring correct thing."

## 4.8 Questions an interviewer may ask here

- *How do you stop the model hallucinating?* You don't stop it; you check it. Schema
  first, then a deterministic validator for the property that matters (vocabulary level),
  then a retry with the failure named, then a recorded failure. And you measure the first-
  try and final pass rates per model (Phase 2).
- *Why not use a second LLM to check the first?* For vocabulary, a set lookup is exact,
  free and instant; a model judge would be slower, cost money and be wrong sometimes. A
  judge is for questions code cannot answer, like "does this explanation state the rule
  correctly?" (Phase 11).
- *How do you test a guardrail?* Two sets: things it must accept (correct B1 German,
  inflections, compounds, names) and things it must reject (C1 nouns mid-sentence, non-
  words, English). The second set is what was missing, and why hole 1 survived.
- *What is i+1 and how is it implemented?* Comprehensible input one step beyond current
  level; one tolerated new word per passage, surfaced, not hidden.
