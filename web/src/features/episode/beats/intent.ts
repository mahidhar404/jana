/**
 * Reading a line's intent, so the scene knows how to stand and where to point
 * the camera.
 *
 * Deliberately plain code. Classifying intent with a model call would put an
 * inference round trip between the learner pressing enter and the scene
 * reacting, which is exactly the latency the exercise bank exists to remove —
 * and `intent/intent.md` is explicit that latency is a pedagogy bug rather than
 * a performance nit. Punctuation, a handful of German function words, and the
 * turn's role get this right often enough, and being wrong costs a slightly
 * odd gesture rather than a wrong answer.
 */

import type { PoseName } from "../rig/poses";
import type { Framing } from "../stage/CameraRig";

export type Intent =
  | "greet" | "question" | "answer" | "correct"
  | "surprise" | "agree" | "hesitate" | "statement";

const GREETING = /\b(hallo|guten (morgen|tag|abend)|grüß|servus|willkommen|tschüss|auf wiedersehen)\b/i;
const AGREEMENT = /\b(ja|genau|richtig|stimmt|klar|natürlich|gerne|einverstanden|okay)\b/i;
const HESITATION = /\b(äh|ähm|also|vielleicht|ich weiß nicht|hmm|na ja)\b/i;
const SURPRISE = /\b(wirklich|echt|oh|ach|wow|tatsächlich|im ernst)\b/i;

/** Question words. A German question can lack a question mark in transcription,
 *  but it rarely lacks one of these or verb-first order. */
const W_WORD = /^\s*(wer|was|wo|wann|warum|wieso|weshalb|wie|welche[rsn]?|wohin|woher|womit)\b/i;
const VERB_FIRST = /^\s*(haben|hast|hat|habt|ist|sind|bist|seid|kann|kannst|können|könnt|möchten|möchtest|wollen|willst|darf|dürfen|müssen|musst|werden|wirst|gibt|geht|sehen|sagen|kommen|kommst)\b/i;

export interface Beat {
  intent: Intent;
  pose: PoseName;
  /** Pose for the character who is *not* speaking. A frozen listener is what
   *  breaks a conversation more than a stiff speaker does. */
  listenerPose: PoseName;
  framing: Framing;
}

export function readIntent(text: string, opts: {
  hasCorrection?: boolean;
  isFirstTurn?: boolean;
} = {}): Intent {
  const t = text.trim();
  if (!t) return "statement";
  if (opts.hasCorrection) return "correct";
  if (opts.isFirstTurn && GREETING.test(t)) return "greet";
  if (GREETING.test(t)) return "greet";
  if (t.includes("?") || W_WORD.test(t) || VERB_FIRST.test(t)) return "question";
  if (SURPRISE.test(t) && t.includes("!")) return "surprise";
  if (HESITATION.test(t)) return "hesitate";
  if (AGREEMENT.test(t)) return "agree";
  return "statement";
}

/**
 * Map an intent to a full beat. Framing rotates deliberately: the same shot
 * held for six turns stops reading as a choice, so `statement` alternates
 * between medium and two-shot on turn parity.
 */
export function beatFor(intent: Intent, turn: number): Beat {
  switch (intent) {
    case "greet":
      return { intent, pose: "greet", listenerPose: "listen", framing: "wide" };
    case "question":
      return { intent, pose: "question", listenerPose: "listen", framing: "medium" };
    case "answer":
      return { intent, pose: "answer", listenerPose: "listen", framing: "medium" };
    case "correct":
      // Close, because a correction is the moment that has to land.
      return { intent, pose: "correct", listenerPose: "listen", framing: "close" };
    case "surprise":
      return { intent, pose: "surprise", listenerPose: "surprise", framing: "close" };
    case "agree":
      return { intent, pose: "agree", listenerPose: "speak", framing: "twoShot" };
    case "hesitate":
      return { intent, pose: "think", listenerPose: "listen", framing: "medium" };
    case "statement":
    default:
      return {
        intent: "statement",
        pose: "speak",
        listenerPose: "listen",
        framing: turn % 3 === 0 ? "twoShot" : "medium",
      };
  }
}

/** The learner's turn to type: put the camera behind them, looking at the
 *  person waiting — which is what actually happens in the situation. */
export const AWAITING_INPUT: Beat = {
  intent: "question",
  pose: "listen",
  listenerPose: "idle",
  framing: "ots",
};
