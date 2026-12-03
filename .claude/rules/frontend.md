---
paths:
  - "web/src/**"
  - "web/*.js"
  - "web/*.json"
---

# Working in the React app

## The build step is not optional

FastAPI serves `backend/static/app/`, which is Vite's output. Editing `web/src/` and
reloading the browser shows the **old** bundle. Run `cd web && npm run build`, or use
`npm run dev` on 5180 which proxies the API to 8420.

Verify a change in the browser before reporting it done. "The code looks right" is not
verification for anything with a UI.

## German text is the layout constraint

`Aufenthaltsgenehmigung` is one word. `Krankenversicherungskarte` is one word. English
placeholder text will never surface the overflow that German produces on a real screen.

- Every component is checked against the longest realistic German string it can receive.
- Never `text-overflow: ellipsis` on a German word the learner is meant to read. Wrap,
  shrink, or reflow — truncating the material is worse than an imperfect line break.
- German stays on screen. It is not cleared when the next turn arrives; the transcript
  is the archive and the scene is the performance.

## State

Server state is fetched, never mirrored. If the component and the database disagree,
the database is right — refetch rather than patching local state to match what you
believe happened.

The two-call story exchange (`speak` then `reply`, gated by `pending`) is deliberate.
A single call that returns both breaks the pause the learner needs between turns.
Do not "simplify" it back into one request.

## Interaction

Every control that triggers work shows that work is happening. An 11-second silent
button is indistinguishable from a broken one, and the learner's retrieval attempt
dies in the gap.

Keyboard reachable, visible focus, and `prefers-reduced-motion` respected — the scene
animates, and someone who needs it stilled must be able to still it.
