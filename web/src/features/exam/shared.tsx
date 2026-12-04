import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { stopSpeaking } from "@/lib/speech";
import type { Modul, TeilEnvelope } from "@/lib/types";
import { Line } from "@/ui/Line";

export interface ShownLine {
  de?: string;
  text?: string;
  en?: string;
  translation?: string;
  lines?: { de?: string; en?: string; translation?: string }[];
}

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
      {instructionDe || instructionEn ? (
        <div className="exam__pair">
          {instructionDe ? <p className="exam__instruction">{instructionDe}</p> : null}
          {instructionEn ? <p className="sub exam__en">{instructionEn}</p> : null}
        </div>
      ) : null}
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

/** German text plus the English stored as `en` or `translation`. */
export function lineOf(value: unknown, fallbackEn = ""): { de: string; en: string } {
  if (typeof value === "string") return { de: value, en: fallbackEn };
  if (value && typeof value === "object") {
    const row = value as {
      de?: string; text?: string; q?: string; en?: string; translation?: string;
    };
    return {
      de: String(row.de ?? row.text ?? row.q ?? ""),
      en: String(row.en ?? row.translation ?? fallbackEn),
    };
  }
  return { de: "", en: fallbackEn };
}

export function englishAt(list: unknown, index: number): string {
  return Array.isArray(list) && typeof list[index] === "string" ? list[index] : "";
}

/** One `Line` per sentence when the payload split them; otherwise the whole string. */
export function Sentences({
  text, en, translation, lines, onWord, className = "", enClassName,
}: {
  text: string;
  en?: unknown;
  translation?: unknown;
  lines?: unknown;
  onWord?: (word: string) => void;
  className?: string;
  enClassName?: string;
}) {
  const stored = typeof en === "string" && en.trim()
    ? en
    : typeof translation === "string" ? translation : "";
  const paired = Array.isArray(lines)
    ? lines.flatMap((item) => {
        const line = lineOf(item);
        return line.de ? [line] : [];
      })
    : [];
  if (paired.length > 1) {
    return (
      <div className={className}>
        {paired.map((line, index) => (
          <Line key={index} text={line.de} en={line.en} onWord={onWord}
                enClassName={enClassName} />
        ))}
      </div>
    );
  }
  return <Line text={text} en={stored} onWord={onWord} className={className}
               enClassName={enClassName} />;
}

export function Choices({
  options, optionsEn, picked, answer, onPick,
}: {
  options: unknown;
  optionsEn?: unknown;
  picked?: string;
  answer?: string;
  onPick: (de: string) => void;
}) {
  const rows = Array.isArray(options) ? options : [];
  return (
    <>
      {rows.map((option, index) => {
        const line = lineOf(option, englishAt(optionsEn, index));
        return (
          <button key={`${line.de}-${index}`} type="button"
                  className={`optbtn ${picked ? (line.de === answer ? "is-right"
                    : line.de === picked ? "is-wrong" : "") : ""}`}
                  disabled={Boolean(picked)}
                  onClick={() => onPick(line.de)}>
            <span lang="de">{line.de}</span>
            {line.en ? <span className="opt__en" lang="en">{line.en}</span> : null}
          </button>
        );
      })}
    </>
  );
}

export function GermanList({
  items, english, marker = "○",
}: {
  items: unknown;
  english?: unknown;
  marker?: string;
}) {
  const rows = Array.isArray(items) ? items : [];
  if (!rows.length) return null;
  return (
    <ul className="checklist">
      {rows.map((item, index) => {
        const line = lineOf(item, englishAt(english, index));
        return (
          <li key={`${line.de}-${index}`}>
            {marker ? <span>{marker} </span> : null}
            <span lang="de">{line.de}</span>
            {line.en ? <span className="line__en" lang="en">{line.en}</span> : null}
          </li>
        );
      })}
    </ul>
  );
}

/** The exam generators wrap bodies inconsistently. Unwrap without guessing keys. */
export function bodyOf(task: { body?: unknown } | null): Record<string, unknown> {
  const raw = task?.body as Record<string, unknown> | undefined;
  if (!raw) return {};
  if (raw.data && typeof raw.data === "object") return raw.data as Record<string, unknown>;
  return raw;
}
