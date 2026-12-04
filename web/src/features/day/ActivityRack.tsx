import { motion } from "motion/react";
import { useApp } from "@/app/store";
import { dealChild, dealParent, maybe, springSoft } from "@/design/motion";
import { copy } from "@/lib/copy";
import type { Activity, ActivityKind, DayDetail } from "@/lib/types";
import { Loading } from "@/ui/Loading";
import { GermanText } from "@/ui/GermanText";

/**
 * Tapping a day expands it into a rack of cards. The episode is the hero;
 * everything else is generated from it. One card is always the FSRS catch-up
 * queue — Sony's "go back to things you missed," given a face.
 */
export function ActivityRack({ detail }: { detail: DayDetail | null }) {
  const go = useApp((s) => s.go);
  const setTapped = useApp((s) => s.setTapped);

  if (!detail) return <Loading />;
  const { day, act, activities } = detail;

  if (day.state === "locked") {
    return (
      <div className="rack rack--locked">
        <header className="rack__head">
          <p className="reise__kicker">{copy.journey.day(day.day)}</p>
          <h1 className="reise__title">
            <GermanText text={day.title} onWord={setTapped} as="span" inherit />
          </h1>
          {day.title_en ? <p className="muted">{day.title_en}</p> : null}
          <p className="muted">{copy.journey.lockedHint(day.day)}</p>
        </header>
        <button type="button" className="btn btn--ghost btn--quiet"
                onClick={() => go({ name: "codex", focus: "days", day: day.day })}>
          {copy.journey.reviewStory}
        </button>
      </div>
    );
  }

  const open = (kind: ActivityKind) => {
    if (kind === "episode") go({ name: "episode", day: day.day });
    else go({ name: "activity", day: day.day, kind });
  };

  return (
    <div className="rack">
      <header className="rack__head">
        <p className="reise__kicker">{copy.journey.act(act.id, act.name)}</p>
        <h1 className="reise__title">
          {copy.journey.day(day.day)} ·{" "}
          <GermanText text={day.title} onWord={setTapped} as="span" inherit />
        </h1>
        {day.title_en ? <p className="muted">{day.title_en}</p> : null}
        <p className="muted">
          <GermanText text={`${day.setting} · ${day.npc}`} onWord={setTapped}
                      as="span" inherit />
        </p>
        {day.mission ? (
          <p className="rack__mission"><b>{copy.journey.mission}</b> {day.mission}</p>
        ) : null}
        {day.summary ? <p className="muted">{day.summary}</p> : null}
      </header>

      <motion.div className="rack__row" variants={dealParent(0.07)}
                  initial="hidden" animate="show">
        {activities.map((card) => (
          <ActivityCard key={card.kind} card={card} onOpen={() => open(card.kind)} />
        ))}
      </motion.div>
    </div>
  );
}

function ActivityCard({ card, onOpen }: { card: Activity; onOpen: () => void }) {
  const title = titleFor(card);
  const blurb = blurbFor(card);
  const cta = card.kind === "episode"
    ? (card.cta === "resume" ? copy.journey.resume
      : card.cta === "replay" ? copy.journey.replay
      : copy.journey.start)
    : null;

  return (
    <motion.button type="button"
                   className={`acard ${card.hero ? "acard--hero" : ""} acard--${card.kind}`}
                   variants={dealChild} transition={maybe(springSoft)}
                   onClick={onOpen}>
      <span className="acard__kicker">
        {card.kind === "due" ? copy.activities.catchUp
          : card.real_recording ? copy.activities.realRecording
          : copy.activities.now}
      </span>
      <span className="acard__title">{title}</span>
      <span className="acard__blurb">{blurb}</span>
      <span className="acard__meta">
        {copy.activities.minutes(card.minutes)}
        {card.turns ? ` · ${copy.activities.turns(card.turns)}` : ""}
        {card.count && card.kind === "vocabulary"
          ? ` · ${copy.activities.newWords(card.count)}` : ""}
        {card.count && card.kind === "due" ? ` · ${copy.activities.due(card.count)}` : ""}
      </span>
      {cta ? <span className="acard__cta">{cta}</span> : null}
    </motion.button>
  );
}

function titleFor(card: Activity): string {
  switch (card.kind) {
    case "episode": return copy.activities.episode;
    case "vocabulary": return copy.activities.vocabulary;
    case "listening": return copy.activities.listening;
    case "reading": return copy.activities.reading;
    case "writing": return copy.activities.writing;
    case "speaking": return copy.activities.speaking;
    case "grammar": return copy.activities.grammar;
    case "due": return copy.activities.dueToday;
    case "checkpoint": return copy.activities.checkpoint;
  }
}

function blurbFor(card: Activity): string {
  switch (card.kind) {
    case "episode":
      return card.who ?? "";
    case "vocabulary":
      return copy.activities.vocabularyBlurb(card.count ?? 0, card.who ?? "");
    case "listening":
      return copy.activities.listeningBlurb;
    case "reading":
      return copy.activities.readingBlurb;
    case "writing":
      return copy.activities.writingBlurb;
    case "speaking":
      return copy.activities.speakingBlurb;
    case "grammar":
      return copy.activities.grammarBlurb;
    case "due":
      return copy.activities.dueBlurb(card.count ?? 0, card.at_risk ?? 0);
    case "checkpoint":
      return copy.journey.checkpointHint;
  }
}
