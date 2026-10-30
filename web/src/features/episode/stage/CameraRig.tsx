/**
 * The camera.
 *
 * This is the single largest upgrade in the whole scene and the cheapest to
 * build. Two characters lit identically and framed statically read as a
 * diorama; the same two with a camera that pushes in on whoever is talking and
 * throws the other one out of focus read as a film.
 *
 * Every framing is a target position plus a target look-at. The rig damps
 * toward both, so a beat change is a move rather than a cut — and a move is
 * what tells the eye that time is passing inside the scene.
 */

import { useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";

export type Framing = "wide" | "medium" | "close" | "ots" | "twoShot";
export type Side = "left" | "right";

/** Standing marks. The characters never move from these during dialogue —
 *  blocking is the camera's job, not the actors'. */
export const MARK = {
  left: new THREE.Vector3(-0.66, 0, 0.24),
  right: new THREE.Vector3(0.66, 0, -0.06),
} as const;

/**
 * How far each actor is turned back toward the camera, away from a true
 * face-to-face. Staging two people squarely at each other is geometrically
 * honest and dramatically useless: the audience sees two profiles, or the back
 * of a head. Film blocks dialogue "cheated open" — bodies angled toward the
 * lens — so both faces stay readable. 0 is profile, 1 is straight to camera.
 */
export const CHEAT = 0.52;

interface Shot {
  pos: THREE.Vector3;
  look: THREE.Vector3;
  /** Focus distance for the depth-of-field pass, in world units. */
  focus: number;
  fov: number;
}

/**
 * Compute the shot for a framing. `speaker` is the side currently talking, so
 * "medium" always favours whoever has the line.
 */
export function shotFor(framing: Framing, speaker: Side): Shot {
  const s = MARK[speaker];
  const o = MARK[speaker === "left" ? "right" : "left"];
  const head = 1.52;

  switch (framing) {
    case "wide":
      return {
        pos: new THREE.Vector3(0.25, 2.05, 5.3),
        look: new THREE.Vector3(0, 1.2, 0),
        focus: 5.2, fov: 40,
      };

    case "twoShot":
      return {
        pos: new THREE.Vector3(0.08, 1.72, 3.7),
        look: new THREE.Vector3(0, 1.32, 0),
        focus: 3.7, fov: 38,
      };

    case "medium":
      return {
        pos: new THREE.Vector3(s.x * 0.5 + 0.12, 1.66, 3.0),
        look: new THREE.Vector3(s.x * 0.55, 1.36, 0),
        focus: 3.0, fov: 36,
      };

    case "close":
      return {
        pos: new THREE.Vector3(s.x * 0.72 + 0.1, head + 0.06, 2.35),
        look: new THREE.Vector3(s.x * 0.85, head - 0.05, s.z),
        focus: 2.2, fov: 34,
      };

    // Over the listener's shoulder, looking at the speaker. This is the shot
    // that does pedagogical work: on the learner's turn it puts the camera
    // behind them and shows the person waiting for an answer.
    case "ots": {
      const dir = new THREE.Vector3().subVectors(s, o).normalize();
      const pos = o.clone()
        .addScaledVector(dir, -0.75)
        .add(new THREE.Vector3(0, head + 0.16, 0.55));
      return {
        pos,
        look: new THREE.Vector3(s.x, head - 0.04, s.z),
        focus: pos.distanceTo(new THREE.Vector3(s.x, head, s.z)),
        fov: 36,
      };
    }
  }
}

interface CameraRigProps {
  framing: Framing;
  speaker: Side;
  /** Written each frame so the depth-of-field pass can follow focus. */
  onFocus?: (distance: number) => void;
}

export function CameraRig({ framing, speaker, onFocus }: CameraRigProps) {
  const { camera } = useThree();
  const look = useRef(new THREE.Vector3(0, 1.3, 0));
  const shake = useRef(0);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const shot = shotFor(framing, speaker);
    const t = state.clock.elapsedTime;

    // A perfectly still camera reads as CGI. A very small drift — under two
    // centimetres — reads as a operator holding it, and costs nothing.
    const driftX = Math.sin(t * 0.31) * 0.018;
    const driftY = Math.cos(t * 0.24) * 0.014;

    camera.position.x = THREE.MathUtils.damp(camera.position.x, shot.pos.x + driftX, 2.1, dt);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, shot.pos.y + driftY, 2.1, dt);
    camera.position.z = THREE.MathUtils.damp(camera.position.z, shot.pos.z, 2.1, dt);

    look.current.x = THREE.MathUtils.damp(look.current.x, shot.look.x, 2.6, dt);
    look.current.y = THREE.MathUtils.damp(look.current.y, shot.look.y, 2.6, dt);
    look.current.z = THREE.MathUtils.damp(look.current.z, shot.look.z, 2.6, dt);
    camera.lookAt(look.current);

    if (camera instanceof THREE.PerspectiveCamera) {
      const next = THREE.MathUtils.damp(camera.fov, shot.fov, 2.4, dt);
      if (Math.abs(next - camera.fov) > 0.001) {
        camera.fov = next;
        camera.updateProjectionMatrix();
      }
    }

    shake.current = THREE.MathUtils.damp(shake.current, 0, 6, dt);
    onFocus?.(camera.position.distanceTo(look.current));
  });

  return null;
}
