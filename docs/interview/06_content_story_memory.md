# 6. Content: generation, the bank, the story, the tutor, memory and audio

## 6.1 Generation (`backend/generation.py`)

The module docstring states the contract: "Every exercise, exam task and grammar drill is
generated here, so every one passes the same syllabus check on the way out. A generator
that called the model another way would be a generator whose German nobody checked."

```python
@dataclass
class Generated:
    body: dict | None  # the exercise, or None
    provenance: str  # which provider wrote it, or "none"
    coverage: float = 0.0  # share of words in the syllabus
    rejected: list[str] = ...  # words the check refused
    new_words: list[str] = ...  # the one tolerated new word


def generate(conn, instruction, contract, german_keys=frozenset()) -> Generated:
    answer = agent_service.write_exercise(conn, instruction, contract, german_keys)
    ...
```

Two helpers carry the pedagogy:

- `due_words(conn, n, day)`: what an exercise is built around. **Today's story words
  first**, then the FSRS queue fills the rest. The docstring: "meeting `Postleitzahl`
  again in a reading passage, an hour after the border officer asked for it, is a
  retrieval with a cue attached. The same word drawn at random from 2,000 items is a
  cue-free retrieval, which is harder in the useless way."
- `scene_hint(conn, day)`: tells the generator to set the exercise in today's scene. "The
  difference between reviewing a word and remembering a moment."

That is the encoding-context mechanism, implemented: practice is anchored to the story.

**Weakness:** `Generated` carries no error, so an offline job that fails to generate can
count the miss but not say why (known issue in STATUS).

## 6.2 The exercise bank (`backend/bank.py`)

### Why it exists

Before it, every `/api/teil` call generated a fresh task, showed it once, and threw it
away. Three losses, from the docstring: the question itself (no revisiting the one the
learner got wrong, no mock exam from graded material), the money and the wait (a paid
call and a multi-second pause on a screen that should feel instant), and the evidence
(which formats produce bad German, which prompts drift, which model was serving when
quality dipped).

**The measured number: 8 ms from the bank against 11.7 s generated.** That is the
concrete form of "latency is a pedagogy bug".

### How it works

- `save(conn, task, item_ids, grammar_point_id)`: writes the whole task body as sorted
  JSON to `exercise`, **idempotent on identical bodies** (same module, Teil and body
  returns the existing id), then embeds the German for search by meaning.
- `unseen(conn, modul, teil, day)`: an exercise the learner has not been shown,
  preferring today's story day, then least seen, then oldest.
- `mark_seen`: increments `seen_count`.
- `TARGET_PER_SLOT = 8`: how many unseen exercises to keep per (module, Teil) before the
  prefetcher (`backend/prefetch.py`) stops adding.

The flow is a **read-through cache with prefetch**: serve from the bank; only if the slot
is empty, generate, save, serve. An offline job fills slots ahead of time.

The separation the docstring draws is right and worth quoting: "The bank is content, not
learner state ... His *attempts* at these exercises are events, and they reference
`exercise_id`, so replaying the log can still say exactly which question he was looking
at."

### Weaknesses

- `seen_count` and `last_seen_at` **are** learner state, kept in the content table and
  updated in place. They cannot be rebuilt from the log. An `exposure` event (the kind
  exists and is never written) would make "has he seen this?" a projection like
  everything else.
- 55 exercises banked. The bank is still mostly empty, so most Teile still pay the
  generation latency the first time.
- No eviction or quality signal: an exercise that the learner overrides or reports as
  wrong stays in the bank.

## 6.3 The story (`backend/story.py`)

### The arc

`ARC` is sixty hand-written scenes, each `(title, setting, who they meet, Goethe B1
topic)`: "Ankunft" at Frankfurt airport with the border officer Frau Weber, "Das Zimmer"
in Neukölln with the landlord Herr Krause, "Das Bürgeramt", "Der erste Arbeitstag",
through "Der Streit" and "Die Entschuldigung" with the neighbour Frau Schulz, "Das
Vorstellungsgespräch", "Die Familie" (a video call to India), to "Der Tag davor" with
Anna. `journey.py` groups them into six acts of ten days ("Arrival", "Finding a rhythm",
"Making a life", "Settling in", "Belonging", "The last stretch"), and every fifth day is
an exam-format checkpoint (`CHECKPOINT_EVERY = 5`).

(The spec says "Hyderabad to Hamburg"; the arc is Frankfurt to Berlin. A small
inconsistency between the docs and the code.)

Why hand-written: the curriculum stays under human control, and the model does "the
thing it is good at": dialogue within a scene.

### A day

- `TURNS_PER_DAY = 12`: "a session, not a marathon"; about fifteen minutes. The first
  design allowed fifty turns, which was "an hour that never finishes, so the map never
  moves".
- `open_day` creates the day from the arc with an opening line from the other character.
- `speak` handles the learner's line (chapter 2.5): German is corrected, English is
  rendered into German by the learner's character. Then `reply` produces the other
  character's line. **Two calls on purpose**: doing both in one request meant four or
  five seconds where the learner had spoken and the scene showed nothing, "and then his
  line and the answer appeared together. Conversation does not work like that."

### The story is a review mechanism

`REVIEW_OFFSETS = (1, 3, 7, 16, 35)`: a word met on day N is brought back into the
conversation on days N+1, N+3, N+7, N+16 and N+35. Expanding intervals, capped at 35 days
"so that a word met in September is still revisited before January".

`_targets` blends two sources for today's word list:

1. What FSRS says is due (the drill scheduler).
2. What the story "owes back" (`recall_targets`: words from the revisit days, oldest
   first, "because the oldest is the closest to being lost").

The docstring's argument: "FSRS alone would drill the right words with no context; the
story alone would introduce new vocabulary and never return to it. Together, a word is met
in a scene, drilled on a card, and then met again in a later scene at an expanding
interval." In the prompt, a recalled word is tagged "he met this in 'Das Bürgeramt',
bring it back".

`link_vocabulary` records which items each turn used (`story_vocab`), resolved through
`wordlookup` (which ranks candidate lemmas by part-of-speech agreement, after a bug where
`gefahren` resolved to `Gefahr`, danger). "Deliberately tolerant: a word that cannot be
resolved is skipped, not guessed at."

### Conversation credits the learner model

`_log_production` credits each target word the learner used: rung 3 if they wrote German
themselves, rung 2 if they wrote English and read the German back ("both are real
exposure, and they are not worth the same"). Correct only if their German had no errors.
An unchecked sentence "says nothing about what he knows" and logs nothing.

### Weaknesses

- **The fixed offsets are not the learner's curve.** `REVIEW_OFFSETS` are classic
  expanding intervals, the same for every word. FSRS knows each word's stability; the
  story could ask FSRS which story words are near their 90% point instead. The two
  schedulers are "complementary" by design, but they can disagree about the same word.
- **The sixty days are not planned.** Each day is a title, a setting and a person. Which
  words are introduced, which grammar point is in focus, which Teil is practised: all
  decided on the day by whatever FSRS has due. Mahi's decision D9: the sixty days are
  planned and saved before day 1 (Phase 5).
- **What the learner typed lives in `story_turn`, not the log.**
- **`_scene(day)` wraps around** (`ARC[(day - 1) % 60]`): day 61 is day 1 again,
  silently.
- **Language detection is two regexes** of marker words. A short German line with no
  marker word may be read as English and "rendered" instead of corrected.

## 6.4 The tutor (`backend/tutor.py`)

Free conversation, scheduled. Its docstring is the best short essay in the codebase on
why conversation beats a quiz for retention: pushed output (Swain), comprehensible input
at i+1 (Krashen), contextual variation (six cues instead of one), immediate corrective
recast. "The quiz is not replaced; it is where an item starts. Conversation is where it
graduates."

The mechanism: the tutor is handed today's due items (`TARGETS_PER_TURN = 4`) and
instructed to work them in; every learner reply is scanned in code (`detect_targets`,
using the lexicon's morphology so `läuft` counts as `laufen`) for which targets were
produced; each is logged as a rung-3 attempt.

**The bug (found 4 December):** `tutor._log_production` logs every detected target as
**correct**, grade Good, without checking the sentence. A learner who writes a wrong form
(`gehte`, which the morphology maps to `gehen`) is credited with a correct production.
The story checks the sentence first; the tutor does not. A plan box in Phase 1 fixes it.

## 6.5 Memory: vector search without a vector database (`backend/memory.py`)

### The decision

Vectors live in SQLite beside the rows they describe: `embedding(kind, ref_id, text,
model, dim, vector BLOB)`. Search is brute-force cosine in numpy:

```python
def search(conn, query, *, kinds=KINDS, limit=8):
    vectors = embed([query])
    if vectors is None:
        raise EmbedderUnavailable
    matrix, rows = _matrix(conn, kinds)  # every stored vector of those kinds
    scores = matrix @ vectors[0]  # unit vectors, so this is cosine
    order = np.argsort(-scores)[:limit]
    ...
```

The reasoning, from the docstring, and it is the answer to "why no vector DB?":

- A vector database would add a network service, a second store to keep consistent with
  SQLite, and an operational surface, in exchange for approximate-nearest-neighbour
  indexing "that matters at ten million vectors and is pure overhead at ten thousand".
- Four months of daily use is about 40,000 rows; brute-force cosine over 40,000 x 768
  float32 is "single-digit milliseconds, and exact rather than approximate".
- One store, one backup, one transaction boundary.
- **When to change:** past roughly 100,000 vectors, or the first time a second process
  needs concurrent writes, move to Postgres with pgvector. The table is already the shape
  pgvector wants, and `model` is in the unique key so a model change is a re-index.

The other session's plan proposed ChromaDB. The course review rejected it: nothing in the
course material shows a retrieval problem at this scale that Chroma solves, and the
course's own production deployment uses pgvector, which is the documented migration path
here. (Chapter 9.)

### What it is used for

- `item`, `story_turn`, `sentence` by default: "find the conversation where I talked
  about renting a flat", which keyword search cannot answer because the learner won't
  remember which words they used.
- `exercise`: bank entries, searchable by meaning.
- `clip`: matching a sentence to a real recording (6.6).
- `related_vocabulary`: items close in meaning to a passage, to widen a day's practice.

### Weaknesses

- **`_matrix` reads every vector from SQLite and rebuilds the numpy matrix on every
  search.** At 7,914 vectors that is a few megabytes per query. "Single-digit
  milliseconds" is true of the matrix multiply, not of the read. The fix is an in-process
  cache invalidated on write; the plan says time it first (Phase 9).
- **Retrieval has never been measured.** There is no retrieval eval: no MRR, no
  recall@k, no test of German against English queries. `nomic-embed-text` is mostly an
  English model; a multilingual encoder (`bge-m3`) may do better on German, and the plan
  only switches if a retrieval eval shows misses (Phase 9).
- **Search is not used to ground generation.** Retrieval feeds bank lookup and clip
  matching; no prompt is built from retrieved context (no RAG in the usual sense). That is
  a deliberate absence: retrieval-augmented few-shot for the correction task is in the
  plan only "if it helps the correction eval".

## 6.6 Real audio (`backend/audio.py`)

Hören plays a real human recording wherever one exists of the exact sentence, and the
browser's speech synthesis only where none does.

- **Offline pipeline:** whisper.cpp (`ggml-large-v3-turbo`) transcribes the German-dense
  parts of the course videos and the exam audio with `-l de`; segments become clips of
  1.4 to 14 seconds with at least three words (`MIN_CLIP_S`, `MAX_CLIP_S`, `MIN_WORDS`);
  `looks_german` filters out English with marker-word regexes; each clip is cut to mp3
  and saved with its transcript. 4,938 clips.
- **Matching:** `find_clip(conn, sentence)` searches the clip embeddings and accepts the
  top hit only at cosine of at least `CLIP_MATCH_THRESHOLD = 0.95`. "The recording of
  this sentence, if one exists. Not a similar one."
- **Fallback, labelled:** no embedder or no match, and the browser speaks the sentence,
  visibly as synthesis.

Why real audio is worth the alignment cost: the exam plays real speakers with real
prosody and reductions; synthesis trains the ear on the wrong signal.

**Weakness:** embedding similarity is a semantic measure, and 0.95 is a strong but not an
exact test of "the same sentence". Two sentences that differ in one word ("Ich gehe nach
Hause" and "Er geht nach Hause") can score high. Where the clip's own transcript is the
answer (dictation), it is consistent; where a clip stands in for a generated sentence, a
string check (normalised edit distance on the transcript) would be the exact test.

The data rule: clips are cut from purchased course video, so `data/` is never in git.

## 6.7 Exam formats (`backend/teile.py`, `modules.py`, `grammar.py`)

All fifteen Teile of the Goethe B1 (Lesen 5, Hören 4, Schreiben 3, Sprechen 3) are
implemented, each as its own interaction. `teile.BUILDERS` maps (module, Teil) to a
builder; each builds a prompt from the day's context and calls `generation.generate`.

The grammar spine (`grammar.py`): grammar points with prerequisites enforced
(`KNOWN_AFTER_REPS = 3` before a dependent point unlocks), each drilled in four shapes
(cloze, transform, choose, order), scheduled by FSRS through `grammar_state`. The answer
and the explanation (`HELD_BACK = ("answer", "why")`) are stripped before the task is
sent to the browser, and marking happens on the server by exercise id.

Known issues (STATUS): Lesen and Hören Teil 1 and 3 fall back to the Teil 2 generator and
keep the requested label; `/api/lesen/answer` and `/api/hoeren/answer` trust the reference
the client sends, so the `correct` they log could be forged (a single-learner risk, but a
real integrity gap); synthesised dictation sends its text to the browser because the
browser speaks it.

## 6.8 Questions an interviewer may ask here

- *Why not a vector database?* The arithmetic in 6.5, the threshold for changing, and
  the fact that the table is already pgvector-shaped.
- *How do you keep generated content cheap and fast?* A bank: every validated generation
  is persisted, idempotently, embedded, and served before anything new is generated;
  prefetch fills slots offline. 8 ms against 11.7 s.
- *How does the story help retention, concretely?* Encoding context (a word attached to a
  scene and a person), spaced re-encounters at expanding intervals, and production in
  conversation logged as FSRS reviews.
- *What would you change about the story?* Pre-plan the sixty days in code (every B1
  headword placed once and brought back at least twice), let FSRS rather than fixed
  offsets decide which story words return, and put the learner's lines in the log.
