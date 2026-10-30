/**
 * The 3D stage: world, actors, camera and post-processing composed together.
 *
 * The post chain is where most of the perceived production value lives. Bloom
 * turns the emissive windows into a city glow, depth of field separates the
 * speaker from everything else, and the vignette holds the frame. None of it is
 * expensive — they are full-screen passes on a scene of a few hundred triangles.
 */

import { Suspense, useRef, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { ContactShadows, PerspectiveCamera, AdaptiveDpr } from "@react-three/drei";
import { EffectComposer, Bloom, DepthOfField, Vignette, SMAA } from "@react-three/postprocessing";
import * as THREE from "three";

import { Character, PALETTES, type Palette } from "./rig/Character";
import { World, WEATHER, type Weather } from "./stage/World";
import { CameraRig, CHEAT, MARK, type Framing, type Side } from "./stage/CameraRig";
import type { PoseName } from "./rig/poses";
import { prefersReducedMotion } from "@/design/motion";

export interface StageActors {
  left: { pose: PoseName; palette: Palette; speaking: boolean };
  right: { pose: PoseName; palette: Palette; speaking: boolean };
}

interface Stage3DProps {
  seed: number;
  weatherKey?: keyof typeof WEATHER;
  framing: Framing;
  speaker: Side;
  actors: StageActors;
}

/** Everything inside the Canvas. Split out because hooks like useFrame are only
 *  legal below the Canvas boundary. */
function SceneContents({ seed, weather, framing, speaker, actors }: {
  seed: number; weather: Weather; framing: Framing; speaker: Side; actors: StageActors;
}) {
  const focus = useRef(4);
  const [focusDistance, setFocusDistance] = useState(4);

  // Each actor turns toward the other, then is cheated back toward the lens so
  // both faces stay readable rather than presenting two profiles.
  const toCamera = 0;
  const cheat = (target: THREE.Vector3, from: THREE.Vector3) => {
    const at = Math.atan2(target.x - from.x, target.z - from.z);
    return at * (1 - CHEAT) + toCamera * CHEAT;
  };
  const faceRight = cheat(MARK.right, MARK.left);
  const faceLeft = cheat(MARK.left, MARK.right);

  return (
    <>
      <PerspectiveCamera makeDefault fov={40} near={0.1} far={120} position={[0.3, 2.5, 7.2]} />
      <CameraRig
        framing={framing}
        speaker={speaker}
        onFocus={(d) => {
          // Only re-render the DoF pass when focus moves meaningfully; writing
          // state every frame would defeat the point of the ref.
          if (Math.abs(d - focus.current) > 0.12) {
            focus.current = d;
            setFocusDistance(d);
          }
        }}
      />

      <World seed={seed} weather={weather} />

      <Character
        position={[MARK.left.x, 0, MARK.left.z]}
        facing={faceRight}
        pose={actors.left.pose}
        palette={actors.left.palette}
        speaking={actors.left.speaking}
        seed={0.2}
      />
      <Character
        position={[MARK.right.x, 0, MARK.right.z]}
        facing={faceLeft}
        pose={actors.right.pose}
        palette={actors.right.palette}
        speaking={actors.right.speaking}
        seed={0.77}
      />

      {/* Contact shadows ground the figures. Without them characters float,
          and floating is the single most common tell of an amateur 3D scene. */}
      <ContactShadows
        position={[0, 0.015, 0]}
        opacity={0.62}
        scale={11}
        blur={2.4}
        far={4}
        resolution={512}
        color="#04060C"
      />

      <EffectComposer multisampling={0}>
        <DepthOfField
          focusDistance={focusDistance / 40}
          focalLength={0.028}
          bokehScale={2.2}
          height={480}
        />
        <Bloom
          intensity={0.85}
          luminanceThreshold={0.62}
          luminanceSmoothing={0.28}
          mipmapBlur
        />
        <Vignette eskil={false} offset={0.24} darkness={0.72} />
        <SMAA />
      </EffectComposer>

      <AdaptiveDpr pixelated />
    </>
  );
}

export function Stage3D({
  seed, weatherKey = "dawn", framing, speaker, actors,
}: Stage3DProps) {
  const weather = WEATHER[weatherKey] ?? WEATHER.dawn!;
  const reduced = prefersReducedMotion();

  return (
    <Canvas
      className="stage3d"
      shadows
      dpr={[1, reduced ? 1.25 : 1.75]}
      gl={{
        antialias: false,
        powerPreference: "high-performance",
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.25,
      }}
      // The scene is static geometry: rendering only when something changed
      // would break the idle breathing, so it runs continuously but at a
      // capped DPR. AdaptiveDpr drops resolution rather than frames on a
      // weaker GPU, which is the right trade for a scene people read text over.
      frameloop="always"
    >
      <Suspense fallback={null}>
        <SceneContents
          seed={seed}
          weather={weather}
          framing={framing}
          speaker={speaker}
          actors={actors}
        />
      </Suspense>
    </Canvas>
  );
}

export { PALETTES };
