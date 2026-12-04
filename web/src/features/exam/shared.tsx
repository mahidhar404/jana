import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { stopSpeaking } from "@/lib/speech";
import type { Modul, TeilEnvelope } from "@/lib/types";

export function Head({
  instructionDe, instructionEn, day, children,
}: {
  instructionDe?: string;
  instructionEn?: string;
  day?: number;
  children: React.ReactNode;
}) {
  return (
    <div className="panel">
      {day ? <p className="anchor">{copy.activities.fromDay(day)}</p> : null}
      {instructionDe ? <p className="exam__instruction">{instructionDe}</p> : null}
      {instructionEn ? <p className="sub exam__en">{instructionEn}</p> : null}
      {children}
    </div>
  );
}

export function TeilTabs({
  value, onChange, count, extra, locked,
}: {
  value: number;
  onChange: (n: number) => void;
  count: number;
  extra?: React.ReactNode;
  locked?: boolean;
}) {
  return (
    <div className="teiltabs">
      {extra}
      {Array.from({ length: count }, (_, i) => i + 1).map((n) => (
        <button key={n} type="button"
                className={`teiltab ${value === n ? "is-active" : ""}`}
                disabled={locked}
                onClick={() => { if (!locked) onChange(n); }}>
          {copy.modules.part(n)}
        </button>
      ))}
    </div>
  );
}

export function VoiceBadge({ source }: { source: string }) {
  return (
    <span className={`voicebadge voicebadge--${source}`}>
      {source === "recording" ? copy.provenance.corpus : copy.status.local}
    </span>
  );
}

export function useTeil<T>(modul: Modul, teil: number, day?: number) {
  const [task, setTask] = useState<TeilEnvelope<T> | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setTask(null);
    setFailed(false);
    api.teil<T>(modul, teil, day)
      .then((t) => { if (live) setTask(t); })
      .catch(() => { if (live) setFailed(true); });
    return () => { live = false; stopSpeaking(); };
  }, [modul, teil, day, attempt]);
  return { task, failed, retry: () => setAttempt((n) => n + 1) };
}

/** A choice is a German string, or German with the English under it once the payload has both. */
export function bilingualOf(option: unknown): { de: string; en: string } {
  if (typeof option === "string") return { de: option, en: "" };
  if (option && typeof option === "object") {
    const row = option as { de?: string; en?: string; text?: string };
    return { de: String(row.de ?? row.text ?? ""), en: String(row.en ?? "") };
  }
  return { de: String(option ?? ""), en: "" };
}

/** The exam generators wrap bodies inconsistently. Unwrap without guessing keys. */
export function bodyOf(task: { body?: unknown } | null): Record<string, unknown> {
  const raw = task?.body as Record<string, unknown> | undefined;
  if (!raw) return {};
  if (raw.data && typeof raw.data === "object") return raw.data as Record<string, unknown>;
  return raw;
}
