# Plan

## Where the brief stands

`docs/BRIEF.md` is at **Stage 1**: the eval harness runs and has a baseline, but the cases
and the scorer are Claude's drafts. Stage 1 is done when Mahi has written 50 cases and
reviewed the scorer, and a baseline over them is committed. Stage 2 waits for that and
for Mahi's explain-back in `docs/LEARNING.md`.

## Done: the eval-first restructure

Bring Jana to the course repos' standard (`undercover/`, `production/`, `agents/`,
`llm_engineering/`) without changing what the learner sees.

- **Retention mechanism.** None directly. It is the measuring instrument for all four:
  a change to how Jana corrects German is now scored before it ships.
- **Day 60.** The learner never sees it. What they see is fewer confident wrong
  corrections, which is what keeps the app trusted on day 60.

### Phase 1: split into backend, agent and context (45d9d59)

- [x] `jana/` becomes `backend/`; every model call moves to `agent/`, reached only
  through `backend/agent_service.py`
- [x] The rule taxonomy lives in `context/grammar_rules.toml`
- [x] A test holds the boundary: `agent/` imports nothing from `backend/`

### Phase 2: the eval harness (71adb25)

- [x] Case file format and validation: `uv run -m evals check`
- [x] Runner, scoring, report, baseline and gate: `uv run -m evals run|gate|baseline`
- [x] Failures from schema errors, timeouts and model errors are counted, not dropped

### Phase 3: the first baseline (9ec804a)

- [x] `gemma4:12b-mlx`, 10 drafted cases, k=5: 45 of 50 pass, schema validity 100%
- [x] Reasoning off for the correction task, measured in `docs/DECISIONS.md`

### Phase 4: the course's checks (3d1ac28)

- [x] ruff under UnderCover's rule set, pyright including the tests, nothing excluded
- [x] pytest with coverage at 80%: 236 tests, 81.6%
- [x] `npm run check` runs Python and web checks; lefthook runs them before every commit
- [x] Two bugs found by the new tests and fixed: `teile.stock` looped forever on a
  duplicate, and a failed gloss merge left the transaction open

### Phase 5: the documentation set

- [x] `AGENTS.md` and `docs/`: SPEC, TECH_STACK, CODE_STANDARDS, PROCESS, BRAND,
  DECISIONS, LEARNING, STATUS, this PLAN; `docs/WORKING_AGREEMENT.md` folded into them
- [x] `CLAUDE.md`, `README.md`, `.claude/rules` and `.claude/skills` point at the docs
  rather than restating them
- [x] The test suite runs without the purchased corpus, and never on `data/jana.db`
- [x] Reviewed against `main` by a fresh subagent and the `architecture-reviewer`.
  Fixed: tests that opened the real database; grammar and dictation answers sent to
  the browser; generated German shown unchecked (tutor replies, grading rewrites,
  grammar answers, corrections); story attempts logged as GOOD when wrong; an
  unreachable embedder reported as "no hits"; embeddings deleted outside `memory`;
  private `lexicon` helpers borrowed; `.env` overrides that could not work; a level
  filter that compared strings; a separable-verb rule that accepted any reversal.
  The rest is listed in `docs/STATUS.md` under Known issues

## Next: finish Stage 1 (waits for Mahi)

- [ ] Mahi decides the open questions in `docs/STATUS.md`: exam date, the `OTHER` rule,
  the label of `prep-002`
- [ ] Mahi reviews `evals/scoring.py` and writes cases to 50
- [ ] Rerun at k=5 and commit the baseline over verified cases
- [ ] Explain-back for Stage 1 in `docs/LEARNING.md`

## Proposed after Stage 1 (not started; each needs Mahi's go)

1. **Instructions as files.** Move the inline prompts in `backend/modules.py`, `teile.py`
   and `grammar.py` to `agent/instructions/`, each with an output schema, so every
   learner-facing generation is reviewable and measurable the same way.
   Success: no prompt string left in `backend/`; the tests and the eval run unchanged.
2. **Level check in the eval report (Stage 2).** Report the share of on-list words for
   every correction the model writes, using `lexicon.check`. Record the spaCy decision
   in `docs/DECISIONS.md`.
3. **Close the review's open items.** The known issues in `docs/STATUS.md`, starting
   with the learner-facing ones: marking Lesen and Hören by exercise id, and saying why
   a label or a generation failed.
4. **MCP server (Stage 4).** `check_sentence`, `get_due_drills`, `submit_answer`,
   `get_progress`, over the same backend functions the web routes call.
