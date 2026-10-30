import { useEffect, useState } from "react";
import { useApp } from "@/app/store";
import { copy } from "@/lib/copy";
import { Reading } from "./Reading";

/**
 * A checkpoint is a measuring instrument, not a reward. Twelve minutes of
 * Lesen Teil 3 — the distinctive matching format — under a visible clock.
 * Time expiry freezes the paper; it does not unmount it. The score is what
 * the learner came here to find out.
 */
export function Checkpoint({ day }: { day: number }) {
  const go = useApp((s) => s.go);
  const [started, setStarted] = useState(false);
  const [left, setLeft] = useState(copy.checkpoint.minutes * 60);
  const [score, setScore] = useState<{ got: number; total: number } | null>(null);
  const frozen = started && left === 0;

  useEffect(() => {
    if (!started || frozen) return;
    const timer = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(timer);
  }, [started, frozen]);

  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");

  if (!started) {
    return (
      <div className="panel center" style={{ minHeight: 280 }}>
        <p className="reise__kicker">{copy.journey.day(day)}</p>
        <h2>{copy.checkpoint.title}</h2>
        <p className="sub">{copy.checkpoint.blurb}</p>
        <p className="muted">{copy.checkpoint.reading} · {copy.checkpoint.minutes} min</p>
        <button type="button" className="btn" onClick={() => setStarted(true)}>
          {copy.checkpoint.start}
        </button>
      </div>
    );
  }

  return (
    <div className={`checkpoint ${frozen ? "is-up" : ""}`}>
      <div className="checkpoint__clock" aria-live="polite">
        {copy.exam.timeLeft(`${mm}:${ss}`)}
        {frozen ? <span className="warn"> · {copy.checkpoint.timeUp}</span> : null}
      </div>
      {score ? (
        <p className={score.got / Math.max(score.total, 1) >= 0.6 ? "ok" : "warn"}
           style={{ textAlign: "center", margin: "8px 0 12px" }}>
          {copy.checkpoint.yourScore(score.got, score.total)}
        </p>
      ) : null}
      <Reading day={day} lockTeil={3} frozen={frozen} onScore={setScore} />
      {frozen ? (
        <div className="row" style={{ justifyContent: "center", marginTop: 16 }}>
          <button type="button" className="btn"
                  onClick={() => go({ name: "journey" })}>
            {copy.checkpoint.back}
          </button>
        </div>
      ) : null}
    </div>
  );
}
