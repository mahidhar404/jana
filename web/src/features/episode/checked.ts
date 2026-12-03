import type { StoryTurn } from "@/lib/types";

/**
 * German a model wrote that did not pass the syllabus check. It stays on screen,
 * labelled, so the learner can see what the correction said; it is never spoken as a
 * line to imitate. Fixed lines are written by hand and need no check.
 */
export function isUnchecked(turn: StoryTurn): boolean {
  return !turn.validated && turn.provenance !== "template";
}
