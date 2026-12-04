import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Health, Stats } from "@/lib/types";
import { Loading } from "@/ui/Loading";

export function Me() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    api.stats().then(setStats).catch(() => {});
    api.health().then(setHealth).catch(() => {});
  }, []);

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
      <div className="scoregrid">
        <Stat n={stats.due} label={copy.me.dueNow} />
        <Stat n={stats.attempts} label={copy.me.answered} />
        <Stat n={stats.tracked} label={copy.me.tracked} />
        <Stat n={stats.strong_on_exam_day} label={copy.me.forecast} />
      </div>
      {health ? (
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
