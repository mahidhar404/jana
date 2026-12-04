# Standing decisions

Each records what was decided, why, and what it costs. Reversing one is allowed;
reversing it without engaging the cost is not. The decisions about the stack and the
agent layer are in `docs/DECISIONS.md`; these are the ones about the learner model.

## The syllabus is the spec, not a frequency list

Vocabulary comes from the Goethe B1 Wortliste, not a top-N frequency list.
A frequency list dilutes the FSRS queue with off-syllabus words that spend review
capacity the exam never tests. **Cost:** the ceiling is the Wortliste's ~2,400 items;
genuinely useful off-list words must be added deliberately.

## Vector search in SQLite, not a vector database

Superseded on 4 December 2026. Recall by meaning is Chroma (`backend/memory.py`,
`data/chroma/`). The paragraph below is the earlier decision and its cost.
`docs/DECISIONS.md` ("Chroma as the only store") is the current one.

Embeddings are unit-normalised float32 BLOBs; search is exact brute-force cosine in
numpy. Measured at 15–38 ms across 2,065 vectors, and it is *exact* — no recall cliff, no
index to tune, no service to run. **Migration threshold: ~100k vectors → pgvector.**
Writing the threshold down is what makes this a decision rather than an omission.

## Generated content is persisted, never discarded

Generation costs 11.7 s; the bank serves in 8 ms. Every validated exercise is saved and
reused. Originally a latency fix, this is now the unit-economics story for multi-user —
generate once, serve many.

## Grammar is a first-class scheduled entity

Grammar points have their own FSRS state and enforced prerequisites, not a static
lesson list. Adjektivdeklination stays locked until Dativ is done, and the learner can
*see* the lock — which teaches the dependency better than any warning text.

## Real recordings beat synthesis, and near-exact match beats coverage

`find_clip()` returns a recording only above 0.95 similarity, falling back to synthesis
otherwise. Measured: exact matches score 1.000, related sentences top out at 0.87.
**A robot saying the right sentence beats a human saying the wrong one.**

## Conversation is scheduled

The tutor receives today's due items from the same scheduler that drives the drills, and
every target word the learner produces is logged as a retrieval. Talking to Jana *is*
studying — which is what makes the story more than a flourish.

## Deliberately absent

No agent framework, no Docker, no Postgres, no fine-tuning, no LLM in the scheduling or
deterministic grading path. Each is real technology; none has earned its place yet.
Adding one before the need is measurable teaches the wrong lesson about architecture.
