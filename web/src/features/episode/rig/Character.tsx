/**
 * A procedural low-poly character with a real 3D joint hierarchy.
 *
 * There is no imported model. Every part is a primitive, and the skeleton is a
 * tree of nested `<group>`s whose rotations are the pose. That means the whole
 * character is authored in code, versioned in git, recoloured per episode, and
 * costs nothing to load — and it means the art direction has to be stylised
 * rather than realistic, which is the correct call anyway: badly-executed
 * realism lands in the uncanny valley and stylisation does not age.
 *
 * The upgrade path, if a modeller is ever hired, is to replace the primitives
 * inside each joint group with skinned meshes. The hierarchy and the pose
 * system stay exactly as they are.
 *
 * Nothing here keyframes. Each joint damps toward its pose target every frame,
 * so any pose can follow any other pose without an authored transition.
 */

import { useRef, useMemo } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { POSES, type Pose, type PoseName } from "./poses";

export interface Palette {
  skin: string;
  hair: string;
  top: string;
  bottom: string;
  shoe: string;
}

export const PALETTES: Record<string, Palette> = {
  learner: { skin: "#C98B5E", hair: "#1E1512", top: "#E8842C", bottom: "#2B3550", shoe: "#15181F" },
  officer: { skin: "#E8BE9A", hair: "#6B4423", top: "#3E6FD6", bottom: "#232A3D", shoe: "#15181F" },
  doctor:  { skin: "#EBC4A4", hair: "#3A2A1E", top: "#F2F4FA", bottom: "#38405A", shoe: "#20242E" },
  friend:  { skin: "#B87A4E", hair: "#241A14", top: "#33D68B", bottom: "#2A3145", shoe: "#181C24" },
};

interface CharacterProps {
  pose: PoseName;
  palette: Palette;
  /** Radians. The whole figure turns to face this heading. */
  facing?: number;
  /** True while this character is the one talking — drives jaw and gesture. */
  speaking?: boolean;
  position?: [number, number, number];
  /** Per-character phase so two figures never breathe or blink in unison. */
  seed?: number;
}

/** How fast a joint converges on its target. Higher is snappier. */
const LAMBDA = 5.2;
const LAMBDA_HEAD = 7.5;

const { damp } = THREE.MathUtils;

export function Character({
  pose, palette, facing = 0, speaking = false,
  position = [0, 0, 0], seed = 0,
}: CharacterProps) {
  const root = useRef<THREE.Group>(null);
  const hips = useRef<THREE.Group>(null);
  const spine = useRef<THREE.Group>(null);
  const chest = useRef<THREE.Group>(null);
  const head = useRef<THREE.Group>(null);
  const jaw = useRef<THREE.Mesh>(null);
  const browL = useRef<THREE.Mesh>(null);
  const browR = useRef<THREE.Mesh>(null);
  const eyeL = useRef<THREE.Mesh>(null);
  const eyeR = useRef<THREE.Mesh>(null);

  const shoulderL = useRef<THREE.Group>(null);
  const elbowL = useRef<THREE.Group>(null);
  const shoulderR = useRef<THREE.Group>(null);
  const elbowR = useRef<THREE.Group>(null);
  const hipL = useRef<THREE.Group>(null);
  const kneeL = useRef<THREE.Group>(null);
  const hipR = useRef<THREE.Group>(null);
  const kneeR = useRef<THREE.Group>(null);

  // Materials are built once and shared across every mesh that uses them —
  // a character rebuilding materials per frame is the classic R3F stutter.
  const mats = useMemo(() => ({
    skin: new THREE.MeshStandardMaterial({ color: palette.skin, roughness: 0.85 }),
    hair: new THREE.MeshStandardMaterial({ color: palette.hair, roughness: 0.95 }),
    top: new THREE.MeshStandardMaterial({ color: palette.top, roughness: 0.72 }),
    bottom: new THREE.MeshStandardMaterial({ color: palette.bottom, roughness: 0.8 }),
    shoe: new THREE.MeshStandardMaterial({ color: palette.shoe, roughness: 0.6 }),
    dark: new THREE.MeshStandardMaterial({ color: "#14100E", roughness: 0.4 }),
    mouth: new THREE.MeshStandardMaterial({ color: "#4A211F", roughness: 0.6 }),
  }), [palette]);

  useFrame((state, delta) => {
    const p: Pose = POSES[pose] ?? POSES.idle;
    const t = state.clock.elapsedTime + seed * 7.3;
    // Clamp: a tab returning from background delivers a huge delta, which
    // snaps every joint and looks like a glitch rather than a movement.
    const dt = Math.min(delta, 0.05);

    // --- breath and idle sway. Always on: a perfectly still figure reads dead.
    const breath = Math.sin(t * 1.15) * 0.011;
    const sway = Math.sin(t * 0.42) * 0.02;

    if (root.current) {
      root.current.rotation.y = damp(root.current.rotation.y, facing, 3.4, dt);
    }
    if (hips.current) {
      hips.current.position.y = damp(hips.current.position.y, 0.92 + p.hipY + breath, LAMBDA, dt);
      hips.current.rotation.z = damp(hips.current.rotation.z, p.weight * 0.06 + sway * 0.5, LAMBDA, dt);
      hips.current.position.x = damp(hips.current.position.x, p.weight * 0.035, LAMBDA, dt);
    }
    if (spine.current) {
      spine.current.rotation.x = damp(spine.current.rotation.x, p.lean + p.spine, LAMBDA, dt);
      spine.current.rotation.y = damp(spine.current.rotation.y, p.twist, LAMBDA, dt);
    }
    if (chest.current) {
      chest.current.rotation.z = damp(chest.current.rotation.z, sway, LAMBDA, dt);
    }

    if (head.current) {
      // A speaking head moves; a listening head mostly holds. The small
      // continuous motion while speaking is what stops it reading as a puppet.
      const talkNod = speaking ? Math.sin(t * 3.1) * 0.028 : 0;
      const talkYaw = speaking ? Math.sin(t * 2.2) * 0.035 : 0;
      head.current.rotation.x = damp(head.current.rotation.x, p.headPitch + talkNod, LAMBDA_HEAD, dt);
      head.current.rotation.y = damp(head.current.rotation.y, p.headYaw + talkYaw, LAMBDA_HEAD, dt);
      head.current.rotation.z = damp(head.current.rotation.z, p.headRoll, LAMBDA_HEAD, dt);
    }

    // --- jaw. Not visemes: an open/close cycle with irregular amplitude, which
    // is enough for the face to read as producing sound rather than holding a shape.
    if (jaw.current) {
      const open = speaking
        ? (0.5 + 0.5 * Math.sin(t * 11.5)) * (0.55 + 0.45 * Math.sin(t * 3.7)) * p.jaw
        : 0;
      jaw.current.scale.y = damp(jaw.current.scale.y, 0.22 + open * 1.5, 14, dt);
      jaw.current.position.y = damp(jaw.current.position.y, -0.075 - open * 0.03, 14, dt);
    }

    // --- brows and blink. Offset per character; two figures blinking together
    // looks more mechanical than not blinking at all.
    const browY = 0.052 + p.brow * 0.022;
    if (browL.current) browL.current.position.y = damp(browL.current.position.y, browY, 9, dt);
    if (browR.current) browR.current.position.y = damp(browR.current.position.y, browY, 9, dt);

    const cycle = (t % 5.4) / 5.4;
    const lid = cycle > 0.972 ? 0.08 : 1;
    if (eyeL.current) eyeL.current.scale.y = damp(eyeL.current.scale.y, lid, 22, dt);
    if (eyeR.current) eyeR.current.scale.y = damp(eyeR.current.scale.y, lid, 22, dt);

    // --- limbs
    const setArm = (
      sh: React.RefObject<THREE.Group | null>,
      el: React.RefObject<THREE.Group | null>,
      a: Pose["armL"], mirror: number,
    ) => {
      if (sh.current) {
        sh.current.rotation.x = damp(sh.current.rotation.x, a.pitch, LAMBDA, dt);
        sh.current.rotation.y = damp(sh.current.rotation.y, a.yaw * mirror, LAMBDA, dt);
        sh.current.rotation.z = damp(sh.current.rotation.z, a.roll * mirror, LAMBDA, dt);
      }
      if (el.current) el.current.rotation.x = damp(el.current.rotation.x, -a.elbow, LAMBDA, dt);
    };
    setArm(shoulderL, elbowL, p.armL, 1);
    setArm(shoulderR, elbowR, p.armR, 1);

    const setLeg = (
      hp: React.RefObject<THREE.Group | null>,
      kn: React.RefObject<THREE.Group | null>,
      l: Pose["legL"],
    ) => {
      if (hp.current) hp.current.rotation.x = damp(hp.current.rotation.x, l.hip, LAMBDA, dt);
      if (kn.current) kn.current.rotation.x = damp(kn.current.rotation.x, l.knee, LAMBDA, dt);
    };
    setLeg(hipL, kneeL, p.legL);
    setLeg(hipR, kneeR, p.legR);
  });

  return (
    <group ref={root} position={position}>
      <group ref={hips} position={[0, 0.92, 0]}>

        {/* ---------------------------------------------------------- legs */}
        <group ref={hipL} position={[0.085, 0, 0]}>
          <mesh castShadow position={[0, -0.21, 0]} material={mats.bottom}>
            <capsuleGeometry args={[0.072, 0.32, 4, 10]} />
          </mesh>
          <group ref={kneeL} position={[0, -0.44, 0]}>
            <mesh castShadow position={[0, -0.2, 0]} material={mats.bottom}>
              <capsuleGeometry args={[0.06, 0.3, 4, 10]} />
            </mesh>
            <mesh castShadow position={[0, -0.4, 0.04]} material={mats.shoe}>
              <boxGeometry args={[0.11, 0.07, 0.2]} />
            </mesh>
          </group>
        </group>
        <group ref={hipR} position={[-0.085, 0, 0]}>
          <mesh castShadow position={[0, -0.21, 0]} material={mats.bottom}>
            <capsuleGeometry args={[0.072, 0.32, 4, 10]} />
          </mesh>
          <group ref={kneeR} position={[0, -0.44, 0]}>
            <mesh castShadow position={[0, -0.2, 0]} material={mats.bottom}>
              <capsuleGeometry args={[0.06, 0.3, 4, 10]} />
            </mesh>
            <mesh castShadow position={[0, -0.4, 0.04]} material={mats.shoe}>
              <boxGeometry args={[0.11, 0.07, 0.2]} />
            </mesh>
          </group>
        </group>

        {/* --------------------------------------------------------- torso */}
        <group ref={spine}>
          <mesh castShadow position={[0, 0.17, 0]} material={mats.top}>
            <capsuleGeometry args={[0.155, 0.24, 5, 14]} />
          </mesh>
          <group ref={chest} position={[0, 0.34, 0]}>
            <mesh castShadow position={[0, 0.02, 0]} material={mats.top}>
              <capsuleGeometry args={[0.168, 0.16, 5, 14]} />
            </mesh>

            {/* ------------------------------------------------------ arms */}
            <group ref={shoulderL} position={[0.185, 0.06, 0]}>
              <mesh castShadow position={[0, -0.15, 0]} material={mats.top}>
                <capsuleGeometry args={[0.052, 0.2, 4, 10]} />
              </mesh>
              <group ref={elbowL} position={[0, -0.3, 0]}>
                <mesh castShadow position={[0, -0.13, 0]} material={mats.skin}>
                  <capsuleGeometry args={[0.045, 0.18, 4, 10]} />
                </mesh>
                <mesh castShadow position={[0, -0.27, 0]} material={mats.skin}>
                  <sphereGeometry args={[0.055, 12, 10]} />
                </mesh>
              </group>
            </group>
            <group ref={shoulderR} position={[-0.185, 0.06, 0]}>
              <mesh castShadow position={[0, -0.15, 0]} material={mats.top}>
                <capsuleGeometry args={[0.052, 0.2, 4, 10]} />
              </mesh>
              <group ref={elbowR} position={[0, -0.3, 0]}>
                <mesh castShadow position={[0, -0.13, 0]} material={mats.skin}>
                  <capsuleGeometry args={[0.045, 0.18, 4, 10]} />
                </mesh>
                <mesh castShadow position={[0, -0.27, 0]} material={mats.skin}>
                  <sphereGeometry args={[0.055, 12, 10]} />
                </mesh>
              </group>
            </group>

            {/* ------------------------------------------------------ head */}
            <mesh castShadow position={[0, 0.14, 0]} material={mats.skin}>
              <cylinderGeometry args={[0.045, 0.055, 0.08, 10]} />
            </mesh>
            <group ref={head} position={[0, 0.24, 0]}>
              <mesh castShadow material={mats.skin}>
                <sphereGeometry args={[0.145, 22, 18]} />
              </mesh>
              {/* Hair. The sweep angle is the whole trick: at 0.58π the cap
                  reaches below eye level and buries the face, so every head
                  reads as the back of a head however the body is turned. 0.42π
                  stops above the brow, and the cap is pushed back in z so the
                  hairline sits behind the forehead rather than on it. */}
              <mesh castShadow position={[0, 0.016, -0.022]} scale={[1.04, 0.99, 1.06]} material={mats.hair}>
                <sphereGeometry args={[0.146, 20, 16, 0, Math.PI * 2, 0, Math.PI * 0.42]} />
              </mesh>
              {/* Back of the skull, so the thin cap does not expose scalp. */}
              <mesh castShadow position={[0, -0.01, -0.045]} scale={[1.0, 1.0, 0.72]} material={mats.hair}>
                <sphereGeometry args={[0.144, 18, 14, 0, Math.PI * 2, 0, Math.PI * 0.72]} />
              </mesh>

              <mesh ref={eyeL} position={[0.055, 0.014, 0.1245]} material={mats.dark}>
                <sphereGeometry args={[0.0235, 14, 12]} />
              </mesh>
              <mesh ref={eyeR} position={[-0.055, 0.014, 0.1245]} material={mats.dark}>
                <sphereGeometry args={[0.0235, 14, 12]} />
              </mesh>

              <mesh ref={browL} position={[0.052, 0.052, 0.13]} rotation={[0, 0, -0.12]} material={mats.hair}>
                <boxGeometry args={[0.045, 0.009, 0.012]} />
              </mesh>
              <mesh ref={browR} position={[-0.052, 0.052, 0.13]} rotation={[0, 0, 0.12]} material={mats.hair}>
                <boxGeometry args={[0.045, 0.009, 0.012]} />
              </mesh>

              <mesh position={[0, -0.012, 0.142]} material={mats.skin}>
                <coneGeometry args={[0.018, 0.042, 8]} />
              </mesh>
              <mesh ref={jaw} position={[0, -0.075, 0.128]} scale={[1, 0.22, 1]} material={mats.mouth}>
                <sphereGeometry args={[0.038, 14, 12]} />
              </mesh>
            </group>
          </group>
        </group>
      </group>
    </group>
  );
}
