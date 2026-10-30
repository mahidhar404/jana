/**
 * The environment: a street corridor the characters stand in.
 *
 * Procedural rather than modelled — buildings are boxes placed by a seeded
 * random walk, so every episode gets a different but *stable* street from its
 * day number. Nothing is loaded, nothing is textured, and the whole scene is a
 * few hundred triangles.
 *
 * What sells it is not geometry, it is light: a low key light for long shadows,
 * fog for depth, and emissive windows for the bloom pass to pick up. That is
 * the same trade real stylised games make.
 */

import { useMemo } from "react";
import * as THREE from "three";

/** Deterministic PRNG so day 17 always produces the same street. */
function rng(seed: number) {
  let s = seed * 9301 + 49297;
  return () => {
    s = (s * 9301 + 49297) % 233280;
    return s / 233280;
  };
}

export interface Weather {
  /** Sky and fog colours, and the key light tint. */
  sky: string;
  horizon: string;
  fog: string;
  key: string;
  fill: string;
  /** Sun elevation and azimuth in degrees. */
  sunAngle: [number, number];
  intensity: number;
}

/** One palette per act. Time of day is the strongest signal that days differ. */
export const WEATHER: Record<string, Weather> = {
  dawn:  { sky: "#2A3E63", horizon: "#F0A268", fog: "#35507C", key: "#FFC894", fill: "#6E8FC4", sunAngle: [11, 38], intensity: 3.4 },
  day:   { sky: "#4A7FC1", horizon: "#BBD3EC", fog: "#8FAECB", key: "#FFF4E2", fill: "#7FA3CC", sunAngle: [52, 24], intensity: 3.0 },
  dusk:  { sky: "#1E2842", horizon: "#D4744C", fog: "#3A4463", key: "#FFA968", fill: "#5A72A4", sunAngle: [9, -34], intensity: 3.0 },
  night: { sky: "#101830", horizon: "#1E2E4E", fog: "#18233C", key: "#A8C4F0", fill: "#3A4E80", sunAngle: [26, -60], intensity: 1.3 },
};

interface WorldProps {
  seed: number;
  weather: Weather;
}

export function World({ seed, weather }: WorldProps) {
  const buildings = useMemo(() => {
    const random = rng(seed);
    const out: {
      pos: [number, number, number];
      size: [number, number, number];
      tone: string;
      lit: boolean;
    }[] = [];

    // Two rows facing each other, forming a corridor the camera looks down.
    for (const side of [-1, 1]) {
      let z = -26;
      while (z < 14) {
        const depth = 3.4 + random() * 3.2;
        const height = 4.5 + random() * 11;
        const width = 3.2 + random() * 2.4;
        const offset = 6.4 + random() * 1.1;
        out.push({
          pos: [side * offset, height / 2, z + depth / 2],
          size: [width, height, depth],
          tone: ["#1B2233", "#232B3E", "#161C2B", "#28304a"][Math.floor(random() * 4)] ?? "#1B2233",
          lit: random() > 0.35,
        });
        z += depth + 0.35 + random() * 0.7;
      }
    }
    return out;
  }, [seed]);

  /** Window grids as one emissive instanced mesh per building keeps draw calls
   *  flat; at this count a merged geometry is unnecessary. */
  const windows = useMemo(() => {
    const random = rng(seed + 77);
    const out: { pos: [number, number, number]; on: boolean }[] = [];
    for (const b of buildings) {
      if (!b.lit) continue;
      const [bx, by, bz] = b.pos;
      const [, bh, bd] = b.size;
      const rows = Math.max(2, Math.floor(bh / 1.5));
      const cols = Math.max(2, Math.floor(bd / 1.5));
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          if (random() > 0.55) continue;
          out.push({
            pos: [
              bx + (bx > 0 ? -b.size[0] / 2 - 0.02 : b.size[0] / 2 + 0.02),
              by - bh / 2 + 1.1 + r * 1.45,
              bz - bd / 2 + 0.9 + c * 1.4,
            ],
            on: random() > 0.3,
          });
        }
      }
    }
    return out;
  }, [buildings, seed]);

  const [elev, azim] = weather.sunAngle;
  const rad = Math.PI / 180;
  const sun: [number, number, number] = [
    Math.cos(elev * rad) * Math.sin(azim * rad) * 30,
    Math.sin(elev * rad) * 30,
    Math.cos(elev * rad) * Math.cos(azim * rad) * 30,
  ];

  return (
    <>
      <fog attach="fog" args={[weather.fog, 14, 52]} />
      <color attach="background" args={[weather.sky]} />

      {/* Key light. Low and warm — long shadows are most of the drama. */}
      <directionalLight
        position={sun}
        intensity={weather.intensity}
        color={weather.key}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0004}
        shadow-camera-near={1}
        shadow-camera-far={60}
        shadow-camera-left={-14}
        shadow-camera-right={14}
        shadow-camera-top={14}
        shadow-camera-bottom={-8}
      />
      {/* Sky fill, so shadowed sides are coloured rather than black. */}
      <hemisphereLight args={[weather.sky, weather.fog, 1.5]} />
      <ambientLight intensity={0.9} color={weather.fill} />

      {/* Key fill on the actors' faces, from camera side. Without this the
          figures are lit only from behind and read as silhouettes — correct
          physics, unreadable performance. */}
      <pointLight position={[0, 2.2, 3.6]} intensity={22} distance={15} decay={2} color={weather.key} />
      {/* Rim light from behind, the standard trick that separates a figure
          from the background at this stylisation. */}
      <directionalLight position={[-4, 3.2, -6]} intensity={2.4} color={weather.fill} />

      {/* --------------------------------------------------------- ground */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow position={[0, 0, -6]}>
        <planeGeometry args={[80, 80]} />
        <meshStandardMaterial color="#1A1F2B" roughness={0.92} metalness={0.05} />
      </mesh>

      {/* Pavement strips, slightly raised, to give the corridor edges. */}
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * 4.6, 0.06, -6]} receiveShadow castShadow>
          <boxGeometry args={[2.6, 0.12, 44]} />
          <meshStandardMaterial color="#242A38" roughness={0.9} />
        </mesh>
      ))}

      {/* Centre line, broken — reads as a road without a texture. */}
      {Array.from({ length: 16 }, (_, i) => (
        <mesh key={i} position={[0, 0.011, -22 + i * 2.6]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[0.16, 1.1]} />
          <meshStandardMaterial color="#4A5163" roughness={1} />
        </mesh>
      ))}

      {/* ------------------------------------------------------ buildings */}
      {buildings.map((b, i) => (
        <mesh key={i} position={b.pos} castShadow receiveShadow>
          <boxGeometry args={b.size} />
          <meshStandardMaterial color={b.tone} roughness={0.94} metalness={0.02} />
        </mesh>
      ))}

      {/* Emissive windows. The bloom pass turns these into the city's glow. */}
      {windows.map((w, i) => (
        <mesh key={i} position={w.pos} rotation={[0, Math.PI / 2, 0]}>
          <planeGeometry args={[0.62, 0.78]} />
          <meshStandardMaterial
            color={w.on ? "#FFD79A" : "#0E1420"}
            emissive={w.on ? "#FFC170" : "#000000"}
            emissiveIntensity={w.on ? 2.6 : 0}
            toneMapped={false}
          />
        </mesh>
      ))}

      {/* Street lamps: pole plus an emissive head the bloom picks up. */}
      {[-3, 6].map((z, i) => (
        <group key={i} position={[4.3, 0, z]}>
          <mesh castShadow position={[0, 1.7, 0]}>
            <cylinderGeometry args={[0.045, 0.055, 3.4, 8]} />
            <meshStandardMaterial color="#161B26" roughness={0.7} />
          </mesh>
          <mesh position={[-0.34, 3.4, 0]}>
            <boxGeometry args={[0.7, 0.08, 0.18]} />
            <meshStandardMaterial color="#161B26" roughness={0.7} />
          </mesh>
          <mesh position={[-0.62, 3.32, 0]}>
            <sphereGeometry args={[0.11, 12, 10]} />
            <meshStandardMaterial
              color="#FFE0AC" emissive="#FFC170" emissiveIntensity={4} toneMapped={false} />
          </mesh>
          <pointLight position={[-0.62, 3.2, 0]} intensity={9} distance={9} decay={2} color="#FFC170" />
        </group>
      ))}
    </>
  );
}
