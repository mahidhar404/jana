/**
 * The episode, played as a directed scene.
 *
 * Drives the 3D stage from the story's turns: each turn is read for intent,
 * which selects a pose for *both* actors and a camera framing. While the
 * learner is typing, the camera moves over their shoulder to the person
 * waiting for an answer.
 *
 * German stays on screen — the line persists in the caption plate rather than
 * being cleared when the next turn arrives. English is behind a tap: the
 * word-tap lookup already exists, and putting the gloss next to the German
 * trains the eye to skip the sentence.
 */

import { useEffect, useMemo, useState } from "react";
import { Stage3D, PALETTES, type StageActors } from "./Stage3D";
import { AWAITING_INPUT, beatFor, readIntent, type Beat } from "./beats/intent";
import { isUnchecked } from "./checked";
import type { Framing, Side } from "./stage/CameraRig";
import type { Story, StoryTurn } from "@/lib/types";
import { copy } from "@/lib/copy";
import { GermanText } from "@/ui/GermanText";

/** Time of day per act, so a week of episodes does not all look identical. */
function weatherFor(day: number): "dawn" | "day" | "dusk" | "night" {
  const cycle = day % 4;
  return cycle === 0 ? "night" : cycle === 1 ? "dawn" : cycle === 2 ? "day" : "dusk";
}

function paletteFor(npc: string) {
  const n = npc.toLowerCase();
  if (n.includes("ärzt") || n.includes("arzt") || n.includes("doktor")) return PALETTES.doctor!;
  if (n.includes("beamt") || n.includes("polizei")) return PALETTES.officer!;
  return PALETTES.friend!;
}

interface Episode3DProps {
  story: Story;
  /** Index of the turn currently being performed. -1 means awaiting input. */
  activeTurn: number;
  /** True while the learner is typing rather than watching. */
  awaitingInput: boolean;
  /** Hide the floating "tap to hear" cue when a composer already owns that job. */
  showCue?: boolean;
  docked?: boolean;
  onWord?: (word: string) => void;
}

export function Episode3D({
  story, activeTurn, awaitingInput, onWord, showCue = true, docked = false,
}: Episode3DProps) {
  const turn: StoryTurn | undefined = story.turns[activeTurn];

  const beat: Beat = useMemo(() => {
    if (awaitingInput || !turn) return AWAITING_INPUT;
    return beatFor(
      readIntent(turn.de, {
        hasCorrection: Boolean(turn.correction),
        isFirstTurn: turn.ord === 1,
      }),
      turn.ord,
    );
  }, [turn, awaitingInput]);

  const speaker: Side = awaitingInput
    ? "left"
    : turn?.speaker === "learner" ? "left" : "right";

  // A line takes time to say. Holding the speaking flag for its duration is
  // what keeps the jaw moving for the right length rather than a fixed beat.
  const [speaking, setSpeaking] = useState(false);
  const [showEn, setShowEn] = useState(false);
  useEffect(() => {
    if (awaitingInput || !turn?.de) { setSpeaking(false); return; }
    setSpeaking(true);
    const ms = Math.min(9000, 900 + turn.de.length * 52);
    const timer = setTimeout(() => setSpeaking(false), ms);
    return () => clearTimeout(timer);
  }, [turn?.de, turn?.ord, awaitingInput]);
  useEffect(() => { setShowEn(false); }, [turn?.ord]);

  const actors: StageActors = {
    left: {
      palette: PALETTES.learner!,
      pose: speaker === "left" ? beat.pose : beat.listenerPose,
      speaking: speaking && speaker === "left",
    },
    right: {
      palette: paletteFor(story.npc),
      pose: speaker === "right" ? beat.pose : beat.listenerPose,
      speaking: speaking && speaker === "right",
    },
  };

  const framing: Framing = beat.framing;

  return (
    <div className={`ep ${docked ? "ep--docked" : ""}`}>
      <Stage3D
        seed={story.day_number * 31 + 7}
        weatherKey={weatherFor(story.day_number)}
        framing={framing}
        speaker={speaker}
        actors={actors}
      />

      <div className="ep__hud">
        <span className="hchip" style={{ pointerEvents: "auto" }}>
          {copy.journey.day(story.day_number)} ·{" "}
          <GermanText text={story.title} onWord={onWord} as="span" inherit />
        </span>
        <span className="hchip hchip--r">
          {copy.episode.turnOf(story.turns_used, story.turns_target)}
        </span>
      </div>

      {turn ? (
        <div className={`plate ${speaker === "left" ? "plate--l" : "plate--r"}`}>
          <span className="plate__who">
            {turn.speaker === "learner" ? copy.episode.you : story.npc}
          </span>
          <GermanText text={turn.de} onWord={onWord} className="plate__de" />
          {isUnchecked(turn) ? (
            <p className="plate__unchecked">{copy.provenance.unvalidated}</p>
          ) : null}
          {turn.en ? (
            showEn ? (
              <>
                <p className="plate__en">{turn.en}</p>
                <button type="button" className="plate__enbtn"
                        onClick={() => setShowEn(false)}>
                  {copy.episode.hideEnglish}
                </button>
              </>
            ) : (
              <button type="button" className="plate__enbtn"
                      onClick={() => setShowEn(true)}>
                {copy.episode.showEnglish}
              </button>
            )
          ) : null}
          {turn.correction ? (
            <p className="plate__fix">{copy.episode.corrected}: {turn.correction}</p>
          ) : null}
        </div>
      ) : null}

      {awaitingInput && showCue ? (
        <div className="ep__cue">{copy.episode.theirTurn}</div>
      ) : null}
    </div>
  );
}
