/**
 * The motion system.
 *
 * Everything in the app animates on `transform`, `opacity` and `filter` only —
 * those are the properties the compositor can handle without a layout pass. The
 * budget that governs all of it: **60 fps, and the composer never blocks.** A
 * dropped frame while someone is retrieving a German sentence costs more than
 * any effect is worth, so an animation that delays input gets cut rather than
 * tuned.
 *
 * Springs rather than durations wherever something is responding to the learner.
 * Duration curves are for ambient motion that nobody triggered.
 */

import type { Transition, Variants } from "motion/react";

// ------------------------------------------------------------------- springs

/** Default. Settles quickly, barely overshoots — for anything the learner did. */
export const spring: Transition = { type: "spring", stiffness: 420, damping: 34, mass: 0.9 };

/** Heavier. For large surfaces: cards expanding, panels entering. */
export const springSoft: Transition = { type: "spring", stiffness: 240, damping: 30, mass: 1.1 };

/** Overshoots visibly. Reserve for arrivals — a node unlocking, a card dealt. */
export const springPop: Transition = { type: "spring", stiffness: 520, damping: 22, mass: 0.8 };

/** Slow and heavy. The camera, which should feel like it has weight. */
export const springCamera: Transition = { type: "spring", stiffness: 130, damping: 26, mass: 1.4 };

// ------------------------------------------------------------------- curves

export const ease = [0.22, 1, 0.36, 1] as const;
export const easeIn = [0.55, 0, 1, 0.45] as const;

export const dur = { fast: 0.14, mid: 0.26, slow: 0.44, scene: 0.9 } as const;

// ------------------------------------------------------------------ variants

/** Enter from below. The default for anything appearing in place. */
export const rise: Variants = {
  hidden: { opacity: 0, y: 14 },
  show: { opacity: 1, y: 0, transition: springSoft },
  exit: { opacity: 0, y: -8, transition: { duration: dur.fast, ease: easeIn } },
};

/** Scale in from slightly small. For bubbles, cards, popovers. */
export const pop: Variants = {
  hidden: { opacity: 0, scale: 0.94, y: 10 },
  show: { opacity: 1, scale: 1, y: 0, transition: springPop },
  exit: { opacity: 0, scale: 0.97, transition: { duration: dur.fast } },
};

/** Parent that deals its children in. Stagger is what makes a rack of cards
 *  read as dealt rather than as painted. */
export const dealParent = (stagger = 0.06): Variants => ({
  hidden: {},
  show: { transition: { staggerChildren: stagger, delayChildren: 0.04 } },
});

export const dealChild: Variants = {
  hidden: { opacity: 0, y: 24, scale: 0.96 },
  show: { opacity: 1, y: 0, scale: 1, transition: springSoft },
};

/** Slide a panel in from the right edge. */
export const slideRight: Variants = {
  hidden: { x: "100%" },
  show: { x: 0, transition: springSoft },
  exit: { x: "100%", transition: { duration: dur.mid, ease: easeIn } },
};

// ------------------------------------------------------------ reduced motion

/**
 * Respect the OS setting at the source rather than only in CSS, because a
 * spring that never settles is worse for a vestibular disorder than one that
 * simply does not run. Components read this once and pass `instant` instead.
 */
export const prefersReducedMotion = (): boolean =>
  typeof window !== "undefined" &&
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

export const instant: Transition = { duration: 0 };

/** Pick the right transition for the current accessibility setting. */
export const maybe = (t: Transition): Transition => (prefersReducedMotion() ? instant : t);
