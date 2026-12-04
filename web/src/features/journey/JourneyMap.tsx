import { useEffect, useRef } from "react";
import { motion } from "motion/react";
import { useApp } from "@/app/store";
import { maybe, spring, springPop } from "@/design/motion";
import { copy } from "@/lib/copy";
import type { Act, Journey, JourneyDay } from "@/lib/types";
import { Loading } from "@/ui/Loading";
import { GermanText } from "@/ui/GermanText";

/**
 * Sixty nodes on a winding path, grouped into acts.
 *
 * Completed days keep a jade ring. Today is the only lit thing. Future days
 * are silhouettes. Every fifth node is a checkpoint in exam format.
 */
export function JourneyMap({ journey }: { journey: Journey | null }) {
  const go = useApp((s) => s.go);
  const setTapped = useApp((s) => s.setTapped);
  const todayRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    todayRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [journey?.today]);

  if (!journey) return <Loading />;

  return (
    <div className="reise">
      <header className="reise__hero">
        <p className="reise__kicker">{copy.app.tagline}</p>
        <h1 className="reise__title">{copy.journey.dayOf(journey.today, journey.total_days)}</h1>
        <p className="muted">{copy.journey.lead}</p>
        <p className="muted">
          {copy.journey.wordsToGo(journey.words_to_b1)}
          {journey.due_today ? ` · ${copy.status.due(journey.due_today)}` : ""}
        </p>
        <button type="button" className="btn btn--ghost btn--quiet"
                onClick={() => go({ name: "codex", focus: "days" })}>
          {copy.journey.reviewStory}
        </button>
      </header>

      {journey.acts.map((act) => (
        <ActBand key={act.id} act={act}
                 days={journey.days.filter((d) => d.day >= act.from_day && d.day <= act.to_day)}
                 todayRef={todayRef}
                 onOpen={(day) => go({ name: "day", day })}
                 onWord={setTapped} />
      ))}
    </div>
  );
}

function ActBand({
  act, days, todayRef, onOpen, onWord,
}: {
  act: Act;
  days: JourneyDay[];
  todayRef: React.RefObject<HTMLButtonElement | null>;
  onOpen: (day: number) => void;
  onWord: (word: string) => void;
}) {
  return (
    <section className="act">
      <header className="act__head">
        <GermanText text={act.place} onWord={onWord} as="span"
                    className="act__name" inherit />
        <span className="act__place">{copy.journey.act(act.id, act.name)}</span>
      </header>
      <div className="act__path">
        <svg className="act__line" viewBox="0 0 100 100" preserveAspectRatio="none"
             aria-hidden="true">
          <path d={wave(days.length)} fill="none" stroke="currentColor" strokeWidth="1.2" />
        </svg>
        {days.map((day, i) => (
          <DayNode key={day.day} day={day} index={i} total={days.length}
                   nodeRef={day.state === "today" ? todayRef : undefined}
                   onOpen={onOpen} onWord={onWord} />
        ))}
      </div>
    </section>
  );
}

function DayNode({
  day, index, total, nodeRef, onOpen, onWord,
}: {
  day: JourneyDay;
  index: number;
  total: number;
  nodeRef?: React.RefObject<HTMLButtonElement | null>;
  onOpen: (day: number) => void;
  onWord: (word: string) => void;
}) {
  const locked = day.state === "locked";
  const x = 50 + Math.sin(index * 0.85) * 28;
  const y = (index / Math.max(1, total - 1)) * 100;
  return (
    <motion.button
      ref={nodeRef as React.Ref<HTMLButtonElement>}
      type="button"
      className={`node node--${day.state} ${day.checkpoint ? "node--check" : ""}`}
      style={{ left: `${x}%`, top: `${y}%` }}
      disabled={locked}
      title={locked ? copy.journey.lockedHint(day.day)
        : day.checkpoint ? copy.journey.checkpointHint : undefined}
      onClick={() => !locked && onOpen(day.day)}
      initial={day.state === "today" ? { scale: 0.7, opacity: 0 } : false}
      animate={{ scale: 1, opacity: 1 }}
      transition={maybe(day.state === "today" ? springPop : spring)}
    >
      <span className="node__ring" />
      <span className="node__n">
        {day.checkpoint ? "◆" : day.state === "done" ? "✓" : day.day}
      </span>
      {day.checkpoint ? (
        <span className="node__label">{copy.journey.checkpoint}</span>
      ) : (
        <GermanText text={day.title} onWord={onWord} as="span"
                    className="node__label" inherit />
      )}
    </motion.button>
  );
}

/** A vertical sine the nodes sit on. ViewBox is 0–100 so CSS can stretch it. */
function wave(n: number): string {
  const steps = Math.max(2, n);
  const pts = Array.from({ length: steps }, (_, i) => {
    const y = (i / (steps - 1)) * 100;
    const x = 50 + Math.sin(i * 0.85) * 28;
    return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
  });
  return pts.join(" ");
}
