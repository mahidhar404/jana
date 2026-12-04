import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { useApp } from "@/app/store";
import { dealChild, dealParent, maybe, spring } from "@/design/motion";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Health, Stats } from "@/lib/types";

const NAV = [
  { name: "journey" as const, label: copy.nav.journey, icon: "◆" },
  { name: "codex" as const, label: copy.nav.codex, icon: "▣" },
  { name: "exam" as const, label: copy.nav.exam, icon: "✎" },
  { name: "me" as const, label: copy.nav.me, icon: "●" },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const route = useApp((s) => s.route);
  const go = useApp((s) => s.go);
  const back = useApp((s) => s.back);
  const history = useApp((s) => s.history);
  const voice = useApp((s) => s.voice);
  const toggleVoice = useApp((s) => s.toggleVoice);

  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    const refresh = () => {
      api.stats().then(setStats).catch(() => {});
      api.health().then(setHealth).catch(() => {});
    };
    refresh();
    const timer = setInterval(refresh, 25000);
    return () => clearInterval(timer);
  }, []);

  const days = stats
    ? Math.ceil((new Date(`${stats.exam_date}T09:00:00`).getTime() - Date.now()) / 864e5)
    : null;
  const nested = route.name === "day" || route.name === "episode" || route.name === "activity";
  const active = route.name === "day" || route.name === "episode" || route.name === "activity"
    ? "journey"
    : route.name;

  return (
    <div className="shell" onClick={() => useApp.getState().setTapped(null)}>
      <header className="topbar">
        {nested && history.length > 0 ? (
          <button type="button" className="btn btn--ghost" onClick={(e) => {
            e.stopPropagation(); back();
          }}>{copy.shell.back}</button>
        ) : (
          <span className="brand">{copy.app.name}</span>
        )}
        <span className="tagline">{copy.app.tagline}</span>
        <div className="topbar__right">
          <button type="button" className="btn btn--ghost"
                  style={{ padding: "5px 12px", fontSize: 12 }}
                  onClick={(e) => { e.stopPropagation(); toggleVoice(); }}>
            {copy.shell.voice}: {voice ? "on" : "off"}
          </button>
          {health ? (
            <span>
              <span className={`dot ${health.deepseek.up ? "dot--on" : "dot--off"}`} />
              {copy.status.remote}
              <span style={{ marginLeft: 12 }} />
              <span className={`dot ${health.gemma.up ? "dot--on" : "dot--off"}`} />
              {copy.status.local}
            </span>
          ) : null}
          {stats ? <span>{copy.status.due(stats.due)}</span> : null}
          {days !== null ? <span>{copy.status.daysToExam(days)}</span> : null}
        </div>
      </header>

      <main className="shell__main">{children}</main>

      <nav className="dock" aria-label="Main">
        <motion.div className="dock__inner" variants={dealParent(0.04)}
                    initial="hidden" animate="show">
          {NAV.map((item) => (
            <motion.button key={item.name} type="button" variants={dealChild}
                           transition={maybe(spring)}
                           className={`dock__btn ${active === item.name ? "is-active" : ""}`}
                           onClick={(e) => { e.stopPropagation(); go({ name: item.name }); }}>
              <span className="dock__icon">{item.icon}</span>
              <span className="dock__label">{item.label}</span>
            </motion.button>
          ))}
        </motion.div>
      </nav>
    </div>
  );
}
