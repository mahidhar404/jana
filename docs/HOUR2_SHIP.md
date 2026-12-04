# Hour 2 ship — 4 December 2026

Start: 2026-12-04 17:38:27 IST. Freeze target T+55, push target T+60.
No force-push. No LoRA. `context/story.md` was not rewritten.

## Landed

The episode is a path through the day's scene.

- The live character is prompted with today's mission, side missions, summary, and the ending. Until the last three of the learner's turns the ending is a direction, not the line he hears. The last three turns are told to land it. The prompt says this is the scene, not a chat.
- Speak options are up to three checked German lines. A scripted learner line from the opening comes first if he has not said it. After that, each option uses a target word the day still owes him (`Wo ist …`, `Ich möchte …`, `Haben Sie …`; for a masculine noun only `Wo ist der …` and `Ist das der …`; `Ich möchte …` for a verb; nothing for any other word). Superseded on `main` by the consolidation (`docs/review/QA_CHANGES.md` row 8): the first version produced `Ich möchte den Kunde.` (weak noun), `Ich möchte schnell.` ("I would like to quick") and `Ich möchte anmelden.` (reflexive dropped). Picking one stores that line. It does not call the correction or rendering model.
- English sits under the German. The episode plate and the transcript show the stored translation, or a glossary line when there is no translation. Exam instructions (Lesen, Hören, Schreiben, Sprechen) keep the German above the English. Exam sentences use the same line, and a reading option that arrives as `{de, en}` shows both.

Also on this branch, already committed before the feature:

- `a9d265a` — model-call text limit and `docs/DATA_SCIENCE_NOTES.md`.
- `4ee8cb1` — product: the day is framed as a mission, and English is under the German title and line (`c3b12b9`).
- `910e408` — PM handoff and the plan matched to the Codex roster (`54fa09c`).
- `6dbe172` — Codex day roster and first-meeting days (`219bf0c` / `37e3ecf`).

With the feature: a future day is refused (HTTP 409) instead of being opened by the request, an opening line is marked validated only when it is inside the vocabulary tolerance, and the journey map counts learner turns the same way the episode does.

## Deferred

- `35fa4ef` (NPC / DeepSeek) stores model-written reply options on the turn and adds a coach that retries a line missing a target word. It rewrites the same story and task files. This ship uses checked frames instead, so that commit was not merged.
- `be3760d` (QA bilingual UI) overlaps the episode and the exam parts. Its exam test was copied in as `web/src/features/exam/ExamParts.test.tsx` and the reading options follow it. The rest of that commit was not merged.
- `cursor/team-staff-structure-4ef1` had no commits beyond `478f511`.
- LoRA, and any rewrite of `context/story.md`.
- The correction eval was not re-run. `npc.md` and `render.md` changed; `evals run --model gemma` needs the local model and was outside this hour.
- The browser was not driven. The episode, the journey plate, and the four exam parts were run in Vitest. The Python suite passed at 84% coverage. `ruff`, `ruff format`, and `pyright` were clean. Vite built `backend/static/app/` (gitignored).

## Checks

```
uv run ruff format --check
uv run ruff check
uv run pyright
uv run pytest --cov          # 84.32%, required 80%
cd web && npx tsc --noEmit
cd web && npx vitest run     # 17 passed
cd web && npx vite build
```
