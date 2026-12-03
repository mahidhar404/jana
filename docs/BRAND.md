# Brand

The tokens live in `web/src/styles.css` and the motion in `web/src/design/motion.ts`.
Use the tokens; never a hand-tuned value.

## The look

- **Dark ground.** `--ground` #06070D, with translucent surfaces and panels over it.
  Ink in three steps: `--ink`, `--ink-2`, `--ink-3`.
- **One warm signature.** The journey is Hyderabad to Hamburg, so the accent is a
  saffron-to-gold gradient (`--grad`, #FF8A2B to #FFC947) that belongs to both flags. It
  is spent in exactly one place at a time: the brand, the active state or the primary
  action. Never as decoration.
- **Gender colours are reserved.** Blue (`--chakra`) for der, rose (`--rose`) for die,
  jade (`--jade`) for das. That is a mnemonic the learner is building; using these
  colours for anything else dilutes it.
- **Type.** Bricolage Grotesque for display, Fira Sans for body, JetBrains Mono for
  labels and numbers. Sizes, spacing, radii and shadows come from the `--t-*`, `--s*`,
  `--r-*` and `--e*` scales.

## Motion

- Everything animates on transform, opacity and filter only.
- The budget is 60 fps, and the composer never blocks: an animation that delays input is
  cut, not tuned.
- Springs for what responds to the learner; duration curves only for ambient motion.
- `prefers-reduced-motion` stills it all.

## Words

- The interface speaks English; German appears only as material. Every interface string
  is in `web/src/lib/copy.ts`.
- The exception is the four exam modules, whose German names are on the certificate:
  English leads, German follows in parentheses.
- German is the layout constraint. Test every component against the longest realistic
  word it can receive (`Krankenversicherungskarte`). Never truncate German the learner is
  meant to read: wrap or reflow.
- German stays on screen. The transcript is the archive; the scene is the performance.
- Honest numbers only. No streaks, points, confetti or lives. A number that can go down
  is believed.
- Every control that starts work shows that work is happening.
