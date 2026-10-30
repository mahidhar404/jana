/**
 * The pose library.
 *
 * A pose is a set of target joint rotations in radians. Nothing here is
 * keyframed: every value is a target that the rig damps toward each frame, so
 * transitions between any two poses are automatic and always smooth. That is
 * what lets a beat change the pose mid-sentence without authoring a transition
 * for each of the 121 possible pairs.
 *
 * Angles are small on purpose. The failure mode of a procedural rig is
 * over-articulation — a character that gestures constantly reads as manic
 * rather than alive. Real conversational body language is mostly weight shift,
 * a little head, and one deliberate gesture per clause.
 */

const d = (deg: number) => (deg * Math.PI) / 180;

/** One arm: shoulder pitch/yaw/roll, then elbow bend. */
export interface ArmPose {
  pitch: number;
  yaw: number;
  roll: number;
  elbow: number;
}

/** One leg: hip pitch, knee bend. */
export interface LegPose {
  hip: number;
  knee: number;
}

export interface Pose {
  /** Vertical offset of the hips. Breathing and weight shifts ride on this. */
  hipY: number;
  /** Side-to-side weight. -1 back foot, +1 front foot. */
  weight: number;
  /** Torso forward lean. Positive leans toward the other character. */
  lean: number;
  /** Torso twist toward the person being addressed. */
  twist: number;
  spine: number;
  headPitch: number;
  headYaw: number;
  headRoll: number;
  /** 0 relaxed, 1 fully raised. Drives brow geometry. */
  brow: number;
  /** 0 closed, 1 open. The mouth is driven separately while speaking. */
  jaw: number;
  armL: ArmPose;
  armR: ArmPose;
  legL: LegPose;
  legR: LegPose;
}

const arm = (pitch: number, yaw: number, roll: number, elbow: number): ArmPose =>
  ({ pitch: d(pitch), yaw: d(yaw), roll: d(roll), elbow: d(elbow) });
const leg = (hip: number, knee: number): LegPose => ({ hip: d(hip), knee: d(knee) });

/** Arms hang, slight asymmetry so it never looks like a mannequin. */
const REST: Pose = {
  hipY: 0, weight: 0, lean: d(2), twist: 0, spine: 0,
  headPitch: 0, headYaw: 0, headRoll: 0, brow: 0, jaw: 0,
  armL: arm(4, 0, 7, 12),
  armR: arm(-3, 0, -6, 9),
  legL: leg(0, 2),
  legR: leg(0, 3),
};

const make = (over: Partial<Pose>): Pose => ({ ...REST, ...over });

/**
 * The named poses a beat can request. Every one of these is a *listening or
 * speaking* posture — walking is handled by the gait system, not from here.
 */
export const POSES = {
  /** Neutral, waiting. Weight slightly back. */
  idle: REST,

  /** Attending to the other person: turned in, head tilted, weight forward. */
  listen: make({
    twist: d(9), lean: d(4), weight: 0.25,
    headYaw: d(12), headRoll: d(4), brow: 0.15,
    armL: arm(6, 0, 9, 16), armR: arm(-2, 0, -5, 11),
  }),

  /** Listening and agreeing. Adds a nod the beat layer drives. */
  agree: make({
    twist: d(8), lean: d(5), weight: 0.3, headPitch: d(6), brow: 0.3,
    armL: arm(5, 0, 8, 14), armR: arm(-2, 0, -5, 10),
  }),

  /** Speaking, neutral. One hand lifted, loose. */
  speak: make({
    twist: d(7), lean: d(4), weight: 0.15, brow: 0.25, jaw: 0.4,
    armL: arm(-18, 14, 26, 52), armR: arm(-4, 0, -7, 14),
  }),

  /** Asking. Open palm forward, brows up, head slightly back. */
  question: make({
    twist: d(10), lean: d(6), weight: 0.2,
    headPitch: d(-5), headRoll: d(-5), brow: 0.85, jaw: 0.45,
    armL: arm(-38, 26, 34, 44), armR: arm(-6, 4, -9, 18),
  }),

  /** Answering with something considered. One hand low and open. */
  answer: make({
    twist: d(6), lean: d(3), weight: 0.1, brow: 0.2, jaw: 0.4,
    armL: arm(-22, 10, 20, 60), armR: arm(-5, 0, -8, 16),
  }),

  /** Correcting: squarer, both hands, more weight. Reads as instruction. */
  correct: make({
    twist: d(4), lean: d(7), weight: 0.35, headPitch: d(-3), brow: 0.6, jaw: 0.4,
    armL: arm(-30, 18, 30, 66), armR: arm(-26, -16, -28, 62),
  }),

  /** Thinking / hesitating. Weight back, head tilted away, one hand near chin. */
  think: make({
    twist: d(-4), lean: d(-3), weight: -0.35,
    headPitch: d(6), headYaw: d(-14), headRoll: d(9), brow: -0.2,
    armL: arm(-64, 30, 16, 118), armR: arm(-2, 0, -6, 20),
  }),

  /** Surprise. Straightens up, brows high, hands drop open. */
  surprise: make({
    lean: d(-6), weight: -0.2, spine: d(-4),
    headPitch: d(-9), brow: 1, jaw: 0.8,
    armL: arm(-14, 22, 30, 22), armR: arm(-12, -20, -28, 20),
  }),

  /** Greeting. Raised hand, open, warm. */
  greet: make({
    twist: d(11), lean: d(5), weight: 0.2, headRoll: d(6), brow: 0.55, jaw: 0.35,
    armL: arm(-96, 22, 26, 30), armR: arm(-4, 0, -7, 13),
  }),

  /** Not understanding. Shoulders up, palms out, head down a touch. */
  shrug: make({
    lean: d(1), weight: -0.15, headPitch: d(5), headRoll: d(-6), brow: 0.5,
    armL: arm(-16, 34, 52, 74), armR: arm(-14, -32, -50, 70),
  }),
} as const;

export type PoseName = keyof typeof POSES;

/** Fallback for any beat whose intent we could not classify. */
export const DEFAULT_POSE: PoseName = "idle";
