import { useState } from "react";
import { copy } from "@/lib/copy";
import { genderClass } from "@/lib/glyphs";
import { speak } from "@/lib/speech";
import type {
  Codex as CodexData,
  CodexDay,
  CodexPerson,
  CodexPlace,
  CodexWord,
  GrammarPoint,
} from "@/lib/types";
import { Loading } from "@/ui/Loading";

type Tab = "words" | "grammar" | "people" | "places";

export function Codex({ book }: { book: CodexData | null }) {
  const [tab, setTab] = useState<Tab>("words");
  if (!book) return <Loading />;

  return (
    <div className="codex">
      <header className="rack__head">
        <p className="reise__kicker">{copy.codex.title}</p>
        <h1 className="reise__title">
          {copy.codex.collected(book.collected_words, book.total_words)}
        </h1>
      </header>
      <div className="teiltabs">
        {(["words", "grammar", "people", "places"] as Tab[]).map((t) => (
          <button key={t} type="button"
                  className={`teiltab ${tab === t ? "is-active" : ""}`}
                  onClick={() => setTab(t)}>
            {copy.codex[t]}
          </button>
        ))}
      </div>
      {tab === "words" ? <WordGrid words={book.words} /> : null}
      {tab === "grammar" ? <GrammarList points={book.grammar} /> : null}
      {tab === "people" ? (
        <>
          <DayRoster days={book.days ?? []} mode="people" />
          <PersonList people={book.people} />
        </>
      ) : null}
      {tab === "places" ? (
        <>
          <DayRoster days={book.days ?? []} mode="places" />
          <PlaceList places={book.places} />
        </>
      ) : null}
    </div>
  );
}

function WordGrid({ words }: { words: CodexWord[] }) {
  if (!words.length) {
    return <p className="muted" style={{ padding: 24 }}>{copy.codex.neverSeen}</p>;
  }
  return (
    <div className="codex__grid">
      {words.map((word) => (
        <button key={word.lemma} type="button"
                className={`codex__chip ${genderClass(word.gender)}`}
                onClick={() => void speak(word.lemma, { rate: 0.85 })}>
          <b>{word.gender ? `${word.gender} ${word.lemma}` : word.lemma}</b>
          <span>{word.en}</span>
          <em>
            {word.stability_days
              ? copy.codex.stableFor(word.stability_days)
              : copy.codex.new}
            {word.first_day ? ` · ${copy.codex.fromDay(word.first_day)}` : ""}
          </em>
        </button>
      ))}
    </div>
  );
}

function GrammarList({ points }: { points: GrammarPoint[] }) {
  return (
    <ul className="codex__list">
      {points.map((p) => (
        <li key={p.id} className={p.locked ? "is-locked" : p.started ? "is-started" : ""}>
          <b>{p.name}</b>
          <span>{p.level}{p.locked ? ` · ${copy.codex.neverSeen}` : p.stability_days
            ? ` · ${copy.codex.stableFor(p.stability_days)}` : ""}</span>
        </li>
      ))}
    </ul>
  );
}

function DayRoster({ days, mode }: { days: CodexDay[]; mode: "people" | "places" }) {
  if (!days.length) return null;
  return (
    <section className="codex__days" aria-label={copy.codex.byDay}>
      <h2 className="codex__section">{copy.codex.byDay}</h2>
      <ul className="codex__list">
        {days.map((d) => (
          <li key={d.day} className={d.written ? "" : "is-locked"}>
            <b>{copy.codex.day(d.day)}{d.title ? ` · ${d.title}` : ""}</b>
            <span>
              {!d.written
                ? copy.codex.unwrittenDay
                : mode === "places"
                  ? (d.place || copy.codex.neverSeen)
                  : (d.people.length ? d.people.join(", ") : copy.codex.neverSeen)}
            </span>
            {d.written && mode === "people" && d.place ? (
              <p className="codex__about">{d.place}</p>
            ) : null}
            {d.written && mode === "places" && d.people.length ? (
              <p className="codex__about">{d.people.join(", ")}</p>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

function PersonList({ people }: { people: CodexPerson[] }) {
  if (!people.length) return <p className="muted" style={{ padding: 24 }}>{copy.codex.unwritten}</p>;
  return (
    <section>
      <h2 className="codex__section">{copy.codex.cast}</h2>
      <ul className="codex__list">
        {people.map((p) => (
          <li key={p.id} className={p.unlocked ? "" : "is-locked"}>
            <b>{p.unlocked ? p.name : "???"}</b>
            <span>{p.unlocked ? p.role : copy.codex.neverSeen} · {copy.codex.fromDay(p.first_day)}</span>
            {p.about ? <p className="codex__about">{p.about}</p> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

function PlaceList({ places }: { places: CodexPlace[] }) {
  if (!places.length) return <p className="muted" style={{ padding: 24 }}>{copy.codex.unwritten}</p>;
  return (
    <section>
      <h2 className="codex__section">{copy.codex.locations}</h2>
      <ul className="codex__list">
        {places.map((p) => (
          <li key={p.id} className={p.unlocked ? "" : "is-locked"}>
            <b>{p.unlocked ? p.name : "???"}</b>
            <span>{copy.codex.fromDay(p.first_day)}</span>
            {p.about ? <p className="codex__about">{p.about}</p> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
