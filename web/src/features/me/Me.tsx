import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Health, Stats } from "@/lib/types";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";

export function Me() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [statsFailed, setStatsFailed] = useState(false);
  const [healthFailed, setHealthFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let live = true;
    setStatsFailed(false);
    setHealthFailed(false);
    api.stats().then((next) => { if (live) setStats(next); }).catch(() => { if (live) setStatsFailed(true); });
    api.health().then((next) => { if (live) setHealth(next); }).catch(() => { if (live) setHealthFailed(true); });
    return () => { live = false; };
  }, [attempt]);

  const retry = () => setAttempt((n) => n + 1);
  if (statsFailed) return <LoadFailed onRetry={retry} />;
  if (!stats) return <Loading />;
  const days = Math.ceil(
    (new Date(`${stats.exam_date}T09:00:00`).getTime() - Date.now()) / 864e5,
  );

  return (
    <div className="me">
      <header className="rack__head">
        <p className="reise__kicker">{copy.me.title}</p>
        <h1 className="reise__title">{copy.me.daysLeft(days)}</h1>
        <p className="muted">{copy.me.examDate}: {stats.exam_date}</p>
      </header>
      {stats.due === 0 ? <p className="me__note">{copy.me.nothingDue}</p> : null}
      <div className="scoregrid">
        <Stat n={stats.due} label={copy.me.dueNow} />
        <Stat n={stats.attempts} label={copy.me.answered} />
        <Stat n={stats.tracked} label={copy.me.tracked} />
        <Stat n={stats.strong_on_exam_day} label={copy.me.forecast} />
      </div>
      <p className="me__note">{copy.me.forecastNote}</p>
      {healthFailed ? <LoadFailed onRetry={retry} /> : health ? (
        <div className="panel" style={{ marginTop: 24 }}>
          <p className="gmap__title">{copy.me.models}</p>
          <p>
            <span className={`dot ${health.deepseek.up ? "dot--on" : "dot--off"}`} />
            {copy.me.remote}: {health.deepseek.model || "—"}
          </p>
          <p>
            <span className={`dot ${health.gemma.up ? "dot--on" : "dot--off"}`} />
            {copy.me.local}: {health.gemma.model || "—"}
          </p>
        </div>
      ) : null}
    </div>
  );
}

function Stat({ n, label }: { n: number; label: string }) {
  return (
    <div className="scorebox">
      <div className="scorebox__n">{n.toLocaleString()}</div>
      <div className="wordcard__pos">{label}</div>
    </div>
  );
}
