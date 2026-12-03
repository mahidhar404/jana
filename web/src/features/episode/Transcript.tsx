import { useEffect, useRef } from "react";
import { copy } from "@/lib/copy";
import { speak } from "@/lib/speech";
import type { StoryTurn } from "@/lib/types";
import { GermanText } from "@/ui/GermanText";
import { isUnchecked } from "./checked";

/**
 * The archive. The stage shows the last line; this holds the conversation
 * so it can be studied. German stays clickable here too — the moment a
 * meaning is wanted is usually the re-read, not the first hearing.
 */
export function Transcript({
  turns, npc, title, day, open, onClose, onWord,
}: {
  turns: StoryTurn[];
  npc: string;
  title: string;
  day: number;
  open: boolean;
  onClose: () => void;
  onWord?: (word: string) => void;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, open]);

  if (!open) return null;

  return (
    <aside className="transcript" onClick={(event) => event.stopPropagation()}>
      <header className="transcript__head">
        <div>
          <span className="transcript__title">
            {copy.journey.day(day)} · {title}
          </span>
          <span className="transcript__count">{turns.length}</span>
        </div>
        <button type="button" className="wordcard__close" onClick={onClose}
                aria-label={copy.word.close}>✕</button>
      </header>

      <div className="transcript__body">
        {turns.length === 0 ? (
          <p className="muted">{copy.episode.transcriptEmpty}</p>
        ) : turns.map((turn, index) => {
          const mine = turn.speaker === "learner";
          const unchecked = isUnchecked(turn);
          return (
            <article key={index} className={`entry ${mine ? "entry--me" : "entry--npc"}`}>
              <div className="entry__who">
                {mine ? copy.episode.you : npc}
                {unchecked ? null : (
                  <button type="button" className="entry__play"
                          onClick={() => void speak(turn.de, { rate: 0.85 })}
                          title={copy.episode.replay}>▶</button>
                )}
              </div>
              <GermanText text={turn.de} onWord={onWord} className="entry__de" />
              {unchecked ? <p className="entry__unchecked">{copy.provenance.unvalidated}</p> : null}
              {turn.en ? <p className="entry__en">{turn.en}</p> : null}
              {mine && turn.input_lang === "en" && turn.learner_input ? (
                <p className="entry__said">{copy.episode.youSaid}: “{turn.learner_input}”</p>
              ) : null}
              {turn.correction ? (
                <p className="entry__fix">{copy.episode.corrected}: {turn.correction}</p>
              ) : null}
            </article>
          );
        })}
        <div ref={endRef} />
      </div>
    </aside>
  );
}
