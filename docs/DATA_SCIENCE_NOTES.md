# Data science notes — 4 December 2026

Measured on this machine from `data/chroma/`, `context/story.md`, `evals/cases/`,
`evals/baselines/`, and `evals/runs/`. No new model call. No LoRA run. No
`storyline improve`. The sixty days stayed as stored under `378216d`.

`evals/runs/` is gitignored. The DeepSeek JSON is on this disk; a fresh clone
has the Gemma baseline and the case file, and not that run.

## Correction evals

`uv run -m evals check` loads `grammar_core.jsonl`: **10 cases, 0 verified**.
Case-file sha `8b6925019621`. Instruction `correction` sha `8473e7c78625`.
Both match the two runs below, so the case file and the correction wording
have not moved since the runs.

The taxonomy in `context/grammar_rules.toml` has nine ids. The cases use seven.
`PREP_CONTRACTION` and `OTHER` have no case. Every case is `verified: false`
and `source` says it was drafted for Mahi to check against a course book.

| | Gemma baseline | DeepSeek run |
|---|---|---|
| File | `evals/baselines/ollama-gemma4-12b-mlx.json` | `evals/runs/2026-12-04T104943+0000-deepseek-deepseek-chat.json` |
| Model string | `ollama:gemma4:12b-mlx` | `deepseek:deepseek-chat` |
| When | 2026-12-03T09:26:22Z | 2026-12-04T10:49:43Z |
| Commit | `71adb25`, clean | `4f8bb39`, dirty |
| k | 5 | 5 |
| Attempts | 50 | 50 |
| Pass rate | 0.90 (45/50) | 0.96 (48/50) |
| pass^k | 0.90 (9/10 cases) | 0.90 (9/10 cases) |
| Schema valid | 1.00 | 1.00 |
| Detection precision / recall | 1.00 / 1.00 | 1.00 / 1.00 |
| Correction accuracy | 1.00 | 1.00 |
| Rule accuracy | 0.875 (35/40 error attempts) | 0.95 (38/40) |
| False alarms | 0 | 0 |
| Mean latency | 1,249 ms | 891 ms |
| Mean tokens in / out | 775 / 84 | 774 / 71 |

The verified block on both records is null. `evals gate` therefore has nothing
to gate (BRIEF §5). There is no `deepseek-deepseek-chat` baseline file.

Every failure on both runs is `prep-002` (`Ich gehe zu die Schule.`). The
corrected sentence is `Ich gehe zur Schule.`, which is in `expected_corrected`.
The rule id on the failure is `PREP_CONTRACTION`. The case asks for
`PREP_DAT_FIXED`. Gemma missed that label on all 5 attempts. DeepSeek missed
it on 2 of 5 and tagged `PREP_DAT_FIXED` on the other 3. Correction accuracy
is 1.00 on both, so the attempt-level gap is that one label.

Case-level pass^k is 9/10 for both. A 95% Wilson interval on 9/10 is
**0.60 to 0.98**. The five repeats of one case are the same input, so 45/50
and 48/50 are not 50 independent sentences. DeepSeek is not promoted from
this run.

### Harness, as of this pass

`uv run -m evals run --model ollama` exits 2. The CLI accepts `deepseek` and
`gemma` only. `npm run evals`, `CLAUDE.md`, `README.md`, `docs/PROCESS.md`,
and the ship-check skill now say `--model gemma`.

`evals gate` looks up `evals/baselines/<slug of the model string>.json`. The
committed file is named for `ollama:gemma4:12b-mlx`. A run today with
`--model gemma` records `gemma:default_model` unless `JANA_GEMMA_MODEL` is
set (`.env.example`), and the gate looks for `gemma-default-model.json`. It
does not open the Ollama file. The miss message now lists the baseline files
that do exist. Scoring an mlx-server run against the Ollama file would need
an explicit new baseline after a clean rerun.

`evals baseline` still refuses a dirty commit. It now also refuses a run
whose instruction sha differs from the file on disk.

A failure row now carries `failed_checks`. A reply that did not parse is
`schema_valid` only. A `prep-002`-shaped miss is `rule_right` only. The two
JSON files already on disk were not rewritten.

## `model_calls`

`store.counts()` on this workspace: **54** rows, all `deepseek:deepseek-chat`,
all `passed` true. Tokens stored: 157,648 in, 15,841 out. Latency sum 140 s.

| Task | Rows | Mean latency | Mean tokens in / out | Prompt length |
|---|--:|--:|--:|--:|
| `Preference` (day comparison) | 32 | 1,461 ms | 2,444 / 85 | 8,000 on every row |
| `StoryVerdict` (judge) | 20 | 4,554 ms | 3,904 / 649 | 8,000 on every row |
| `NpcLine` | 1 | 953 ms | 1,120 / 86 | 3,454 |
| `LearnerLine` | 1 | 1,012 ms | 257 / 40 | 529 |

Absent from the log, though the code can call them: `DayPlan`, `StoryBible`,
`CorrectionResult`, `GrammarExplanation`, `SentenceExplanation`, `TutorTurn`,
`SchreibenGrade`, `SprechenGrade`, `JsonObject` (exercises and word labels).
The sixty-day build's tool rounds are not in this collection. Judge and
compare calls that did land were sliced at 8,000 characters. Reconstructed
judge prompts for the stored days are **11,905–16,094** characters, so every
one of those 52 rows kept the instruction and dropped the day.

`model_calls` is append-only, so those 54 rows stay as stored.
`MODEL_CALL_TEXT_LIMIT` is now 48,000. New judge and compare rows can hold
the day.

`ask_german` used to record only the last attempt, so a syllabus rejection
that a later attempt replaced never entered the log. It now records every
attempt, with the rejected words on the error string. `storyteller` records
`passed` true only when that round's `submit` was accepted, false when a
submit was refused or the call failed, and null on a research round. A
research round is not a passed German answer.

## Story and Codex

`storyline.report()` on the stored plans:

| | |
|---|---|
| Days written | 60 of 60, none missing |
| Mean / median / min / max | 0.8096 / 0.81 / 0.7567 (day 37) / 0.8975 (day 20) |
| Population stdev | 0.0296 |
| Weakest five | 37 (0.7567), 2 (0.7575), 44 (0.7575), 1 (0.7625), 29 (0.7658) |
| Days under 0.78 | 1, 2, 6, 9, 23, 29, 37, 43, 44, 52, 58 |
| Versions | 51 at v1, eight at v2 (3, 8, 11, 27, 35, 36, 45, 46), day 6 at v3 |
| `context/story.md` | 60 day headings; every score matches Chroma |

`378216d` ("Improve the weakest story days and re-export the arc") is an
ancestor of this branch. Day 6 in the export is score 0.775, version 3.
This pass did not run `improve`.

Judge means on the 60 stored verdicts, scores 1–5:

| Criterion | Mean | Days at 3 or below |
|---|--:|--:|
| respect | 4.63 | 1 (day 2) |
| continuity | 4.07 | 1 |
| authenticity | 3.97 | 3 |
| engagement | 3.95 | 6 |
| character | 3.92 | 6 |
| arc | 3.90 | 8 |
| learning | 3.83 | 10 |
| level | 3.10 | 54 |

Level is 3 on 54 days and 4 on 6. No day is 1, 2, or 5. On this set the
level score does not separate days.

`story_runs`: 93 rows. One bible. 92 drafts: 70 champion, 6 "kept the
champion" (wins 1/2; days 8, 27, 45, 46, 37, 2), 16 failed. Every failure
note is `no accepted submission in 12 rounds` (days 2, 3, 4, 5, 6, 8, 9, 10,
11, 24, 26, 27 twice, 49 twice, 50).

### Cast and places

Bible: 13 people, 16 places, 60 outlines. Every cast id appears in at least
one written day. Goethe topic on every day matches `storyplan.SPINE`.
Outline `place_id` matches the written day on all 60. No opening speaker is
outside the cast. Opening length is 6 lines on 41 days, 5 on 18, 4 on one.
No line is over 14 words.

| Person | Bible first day | First written day | Days present | Days as NPC |
|---|--:|--:|--:|--:|
| Mia Hartmann | 3 | 3 | 57 | 19 |
| Jonas Weber | 6 | 6 | 20 | 5 |
| Frau Schulz | 2 | 1 | 16 | 8 |
| Aylin Demir | 18 | 18 | 15 | 4 |
| Klara Hartmann | 31 | 16 | 14 | 3 |
| Wolfgang Hartmann | 31 | 31 | 14 | 6 |
| Heike Hartmann | 31 | 31 | 13 | 2 |
| Reza Karimi | 2 | 2 | 11 | 1 |
| Sabine Krüger | 6 | 6 | 10 | 2 |
| Yusuf Özdemir | 3 | 3 | 8 | 1 |
| Priya Nair | 34 | 34 | 8 | 2 |
| Herr Brandt | 4 | 4 | 6 | 6 |
| Tobias Reuter | 29 | 29 | 2 | 1 |

Klara is on the cast list for days 16 and 17 (`volkspark`, `cafe_kanal`).
She is not the NPC and not an opening speaker there. The bible's first day
for her is 31.

Places used as a day's `place_id`: 15 of 16. **Späti bei Yusuf**
(`spaeti_yusuf`, bible day 3) is never the setting. Yusuf still appears on
8 days. `hausarzt` is bible day 15 and first appears as a setting on day 45,
once. `cafe_kanal` is bible day 9 and first appears on day 5.

`journey.codex` unlocks a person or place when a written plan exists for
their first day, including a day the learner has not played. With 60 days
written, the Codex call returns **13/13 people and 16/16 places unlocked**,
including the Späti, because its bible first day is day 3 and day 3 is
written. Learner events in this workspace are a different set: 32 events,
one `day_opened` (day 1, "Ankunft in Berlin"), 13 `story_turn`, 15
`item_introduced`, 2 `exercise_seen`, 1 `session_started`. `story_vocab` has
33 links, all on that one opened day. The Codex word list is 46 rows (those
links, plus items that have `item_state`). That list is play so far. It is
not the sixty-day curriculum.

### Words the allocator stored

Each saved day has `_targets`: fresh words (no `from_day`) plus review words.
Fresh placements: **294 unique item ids, none repeated**. The workshop asks
for 8 fresh words a day, which would be 480 across 60 days. The bank has
2,988 word rows.

| Fresh words that day | Days |
|--:|--:|
| 8 | 34 |
| 6 | 1 |
| 4 | 1 |
| 3 | 2 |
| 2 | 2 |
| 1 | 2 |
| 0 | 18 |

Review list length: 4 on 43 days, 2 on 12, 0 on 5. Days 15 and 16 stored
`_targets: []`. Their metadata `coverage` is 1.0 because `check_day` uses
1.0 when the target list is empty. The model still filled `target_words`
(14 strings on day 15, 7 on day 16). Those strings are the model's claim,
not the allocator's list.

Stored opening coverage (the metadata field, the fraction of `_targets` used
in the opening): mean 0.607, min 0.25. Three version-1 days are under the
current 0.5 floor: day 1 at 0.375 (8 targets), day 4 at 0.333 (12), day 9
at 0.25 (4, all marked `from_day`). They were kept. A later `improve` is
what would put them through today's gate. This pass did not run one.

Grammar: all 34 `grammar_point` names appear as a day's `grammar_focus`.
26 names appear twice and 8 once (60 days).

### Syllabus recheck

`storyline.outside` against `Workshop.allowed()` (the B1 lexicon, cast and
place name tokens, and Berlin). This is a count, not a rewrite.

Opening lines over `TOLERATED_NEW_WORDS` (1): **none**. Fourteen lines have
exactly one unknown and stay inside that tolerance: `Hm` (day 21), `Ah`
(24, 53), `Ausreden` (26), `Neukölln` (41, 44), `vorhast` (49), `dritt` and
`Erzähl` (51), `Indien` (52, 60), `neunundzwanzigsten` (53), `Schatz` (55),
`versprichst` (59).

Titles are zero-tolerance in `check_day`. Eight stored titles have one word
`outside` would flag today:

| Day | Title | Word |
|--:|---|---|
| 22 | Die Deadline | Deadline |
| 29 | Der Rivale | Rivale |
| 33 | Der skeptische Vater | skeptische |
| 43 | Geld und Ehrlichkeit | Ehrlichkeit |
| 53 | Papiere aus Indien | Indien |
| 55 | Ort, Gäste, Budget | Budget |
| 57 | Zwei Sprachen, ein Gate | Gate |
| 58 | Scherben und eine Rede | Scherben |

Place `name_de` values pass that check. The days remain stored.

## Other measurements, not rerun

`evals/bakeoff_v1.jsonl` is from 2026-08-28. Gemma `gemma4:12b-mlx`, 10
prompts, 10 in syllabus, p50 487 ms. DeepSeek `deepseek-chat`, 20 replies
(the 10 prompts twice), 20 in syllabus, p50 852 ms. The scorer is
`lexicon.check`, which still lets a capitalised mid-sentence word through
as a name. The story workshop uses `outside()` and does not. These rows are
not a current ranking.

`data/train/v1/manifest.json` (2026-12-04T09:21:06Z): 9,607 train, 505
valid, sha `5cdc5d28b3e61d2f`, 9 rows dropped for eval leakage. Sources:
words 5,756, clips 4,272, grammar 63, exercises 0, memory 21. An adapter
directory exists under `data/models/adapters/v1/`. It was not scored against
the correction eval in this pass, and it is not a baseline.

Chroma counts beside the story: words 2,988, lexicon 7,765, clips 4,938,
grammar 34, exercises 56, events 32, memory 297.

## Next experiments

None of these train a model. None of them rewrite a stored day.

1. **Mahi verifies the ten cases**, including the scorer in `evals/scoring.py`.
   Until `verified` is true, the gate gates nothing. The brief asks for 50
   cases of Mahi's, with a split. These ten are the draft.
2. **Mahi labels `prep-002`.** The German `Ich gehe zur Schule.` is in the
   expected list. The open choice is the rule id: `PREP_DAT_FIXED` or
   `PREP_CONTRACTION`. `OTHER` in the taxonomy is the same kind of decision.
3. **After that, one clean-tree DeepSeek k=5**, then `evals baseline` only
   if Mahi asks. The run at `4f8bb39` is dirty, and the cases are unverified.
   The same clean tree should produce a Gemma run whose model string is the
   one `evals gate` will look up. The Ollama file stays the historical
   baseline until that rerun is committed on purpose.
4. **Paired case comparison, once anything is verified.** Count cases that
   flip, rather than two pass rates. With 10 cases, a 0.05 gate is inside
   the Wilson width above.
5. **Why 26 days have fewer than 8 fresh targets**, and why days 15 and 16
   stored an empty list that `check_day` scores as coverage 1.0. Read
   `Workshop.targets` (level filter, glosses that start with `[`, the taken
   set, search size 80). Fixing the empty-list shortcut changes the next
   keep, so it waits until Mahi asks for an `improve`.
6. **Level as a measure.** Fifty-four days share the score 3. A useful next
   read is the `level.reason` strings on those verdicts: either the rubric
   anchor is too coarse, or the openings are actually the same band. That
   is a reading of stored verdicts, not a new judge call.
7. **Trace the tasks that teach.** The log has judge and compare calls, one
   NPC line, and one learner line. Correction, exercises, and the story
   tool rounds are the rows a later training set would need, and they are
   missing or truncated. New calls pick up the longer cap and the per-attempt
   record. Backfilling the sixty days would be a new model run.
8. **Bake-off again only if the question is syllabus rate.** Point it at
   `outside()`, not only `lexicon.check`, and use the same repeat count for
   both models. The August file is not that measurement.

## Open gates for Mahi

- Verify the ten correction cases, and decide `prep-002`'s rule id.
- Promote a DeepSeek baseline only after that, on a clean commit.
- LoRA stays stopped. The v1 adapter is not a candidate.
- Story `378216d` stays. A revert or another `improve` is Mahi's. The title
  list, the three days under 0.5 coverage, and the empty target lists on
  days 15 and 16 are the readings to take into that decision.
- Exam date in `backend/db.py` (7 January 2027) against the brief's late
  December 2026. The forecast uses the code date.
