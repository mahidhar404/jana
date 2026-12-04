import { useEffect, useState } from "react";
import { useApp, type CodexFocus } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { genderClass } from "@/lib/glyphs";
import { speak } from "@/lib/speech";
import type {
  Act,
  Codex as CodexData,
  CodexDay,
  CodexPerson,
  CodexPlace,
  CodexWord,
  GrammarPoint,
  Journey,
} from "@/lib/types";
import { Loading } from "@/ui/Loading";
import { GermanText } from "@/ui/GermanText";

type Tab = CodexFocus;

interface DayFacts {
  state: "done" | "today" | "locked";
  titleEn: string;
  mission: string;
  summary: string;
  checkpoint: boolean;
}

interface StoryIndex {
  acts: Act[];
  byDay: Record<number, DayFacts>;
}

interface DayGroup {
  key: string;
  id?: string;
  label: string;
  days: CodexDay[];
}

/**
 * The written arc is readable here on purpose. Journey still hides future
 * missions, and this screen does not open a locked episode. A person whose
 * scene has not been written stays unnamed — there is nothing to review.
 */
export function Codex({ book }: { book: CodexData | null }) {
  const route = useApp((s) => s.route);
  const go = useApp((s) => s.go);
  const setTapped = useApp((s) => s.setTapped);
  const focus = route.name === "codex" ? route.focus : undefined;
  const routeDay = route.name === "codex" ? route.day : undefined;

  const [tab, setTab] = useState<Tab>(focus ?? "days");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<number | null>(routeDay ?? null);
  const [index, setIndex] = useState<StoryIndex | null>(null);

  useEffect(() => {
    if (focus) setTab(focus);
  }, [focus]);

  useEffect(() => {
    if (routeDay == null) return;
    setTab("days");
    setSelected(routeDay);
    setQuery("");
  }, [routeDay]);

  useEffect(() => {
    let live = true;
    api.journey()
      .then((journey) => {
        if (!live) return;
        const next = indexFrom(journey);
        setIndex(next);
        setSelected((current) => current ?? todayOf(next));
      })
      .catch(() => { if (live) setIndex({ acts: [], byDay: {} }); });
    return () => { live = false; };
  }, []);

  if (!book) return <Loading />;

  const days = book.days ?? [];
  const jumpToDay = (day: number) => {
    setQuery("");
    setTab("days");
    setSelected(day);
    const narrow = typeof window.matchMedia === "function"
      && window.matchMedia("(max-width: 800px)").matches;
    if (narrow) document.getElementById("codex-detail")?.scrollIntoView?.({ block: "nearest" });
  };

  return (
    <div className="codex">
      <header className="rack__head">
        <p className="reise__kicker">{copy.codex.title}</p>
        <h1 className="reise__title">{headline(tab, book)}</h1>
      </header>
      <label className="codex__find">
        <span>{copy.codex.search}</span>
        <input
          type="search"
          className="field"
          value={query}
          placeholder={copy.codex.searchHint}
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>
      <div className="teiltabs" role="tablist" aria-label={copy.codex.title}>
        {TABS.map((item) => (
          <button key={item} type="button" role="tab"
                  id={`codex-tab-${item}`}
                  aria-selected={tab === item}
                  aria-controls={`codex-panel-${item}`}
                  className={`teiltab ${tab === item ? "is-active" : ""}`}
                  onClick={() => setTab(item)}>
            {TAB_LABEL[item]}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`codex-panel-${tab}`} aria-labelledby={`codex-tab-${tab}`}>
        {tab === "days" ? (
          <DaysReview
            days={days}
            query={query}
            acts={index?.acts ?? []}
            facts={index?.byDay ?? null}
            selected={selected}
            onSelect={setSelected}
            onOpen={(day) => go({ name: "day", day })}
            onWord={setTapped}
          />
        ) : null}
        {tab === "words" ? <WordGrid words={book.words.filter((word) => wordMatches(query, word))} filtering={query.trim() !== ""} /> : null}
        {tab === "grammar" ? <GrammarList points={book.grammar.filter((point) => pointMatches(query, point))} filtering={query.trim() !== ""} /> : null}
        {tab === "people" ? (
          <PeoplePane
            people={book.people}
            days={days}
            query={query}
            onJump={jumpToDay}
          />
        ) : null}
        {tab === "places" ? (
          <PlacesPane
            places={book.places}
            days={days}
            query={query}
            onJump={jumpToDay}
          />
        ) : null}
      </div>
    </div>
  );
}

const TABS: Tab[] = ["days", "people", "places", "words", "grammar"];

const TAB_LABEL: Record<Tab, string> = {
  days: copy.codex.days,
  people: copy.codex.people,
  places: copy.codex.places,
  words: copy.codex.words,
  grammar: copy.codex.grammar,
};

function headline(tab: Tab, book: CodexData): string {
  const days = book.days ?? [];
  if (tab === "days") {
    return copy.codex.writtenOf(days.filter((day) => day.written).length, days.length);
  }
  if (tab === "people") {
    return copy.codex.met(book.people.filter((person) => person.unlocked).length, book.people.length);
  }
  if (tab === "places") {
    return copy.codex.met(book.places.filter((place) => place.unlocked).length, book.places.length);
  }
  if (tab === "words") return copy.codex.collected(book.collected_words, book.total_words);
  return copy.codex.started(book.grammar.filter((point) => point.started).length, book.grammar.length);
}

function DaysReview({
  days, query, acts, facts, selected, onSelect, onOpen, onWord,
}: {
  days: CodexDay[];
  query: string;
  acts: Act[];
  facts: Record<number, DayFacts> | null;
  selected: number | null;
  onSelect: (day: number) => void;
  onOpen: (day: number) => void;
  onWord: (word: string) => void;
}) {
  const visible = days.filter((day) => dayMatches(query, day));
  const groups = groupDays(visible, acts);
  const current = selected == null ? undefined : days.find((day) => day.day === selected);
  const filtering = query.trim() !== "";

  return (
    <div className="codex__split">
      <div className="codex__listwrap">
        {groups.some((group) => group.id) ? (
          <div className="codex__jumps">
            {groups.map((group) => group.id ? (
              <button key={group.key} type="button" className="codex__jump"
                      onClick={() => scrollToId(group.id)}>
                {group.label}
              </button>
            ) : null)}
          </div>
        ) : null}
        {filtering ? <p className="muted">{copy.codex.showing(visible.length)}</p> : null}
        {visible.length === 0 ? <p className="muted">{copy.codex.noMatch}</p> : null}
        {groups.map((group) => (
          <section key={group.key} id={group.id} aria-label={group.label}>
            <h2 className="codex__section">{group.label}</h2>
            <div>
              {group.days.map((day) => {
                const meta = [day.place, day.people.join(", ")].filter(Boolean).join(" · ");
                return (
                  <button key={day.day} type="button"
                          className={`codex__day ${selected === day.day ? "is-selected" : ""}`}
                          aria-pressed={selected === day.day}
                          aria-label={dayLabel(day)}
                          onClick={() => onSelect(day.day)}>
                    <span className="codex__dayn">
                      {copy.codex.day(day.day)}
                      {facts?.[day.day]?.checkpoint ? ` · ${copy.journey.checkpoint}` : ""}
                    </span>
                    <span className="codex__daytitle" lang={day.written ? "de" : undefined}>
                      {day.written ? (day.title || day.place) : copy.codex.unwrittenDay}
                    </span>
                    {meta ? (
                      <span className="codex__daymeta" lang="de">{meta}</span>
                    ) : null}
                  </button>
                );
              })}
            </div>
          </section>
        ))}
      </div>
      <DayDetail
        day={current}
        facts={current && facts ? facts[current.day] : undefined}
        known={facts != null}
        onOpen={onOpen}
        onWord={onWord}
      />
    </div>
  );
}

function scrollToId(id: string | undefined) {
  if (!id) return;
  document.getElementById(id)?.scrollIntoView?.({ block: "start" });
}

function DayDetail({
  day, facts, known, onOpen, onWord,
}: {
  day: CodexDay | undefined;
  facts: DayFacts | undefined;
  known: boolean;
  onOpen: (day: number) => void;
  onWord: (word: string) => void;
}) {
  if (!day) {
    return (
      <aside className="codex__detail" id="codex-detail">
        <p className="muted">{copy.codex.pickDay}</p>
      </aside>
    );
  }
  const canOpen = known && day.written && (facts?.state === "today" || facts?.state === "done");
  return (
    <aside className="codex__detail" id="codex-detail" aria-label={copy.codex.day(day.day)}>
      <p className="codex__dayn">
        {copy.codex.day(day.day)}
        {facts?.checkpoint ? ` · ${copy.journey.checkpoint}` : ""}
      </p>
      {day.title ? (
        <GermanText text={day.title} onWord={onWord} as="h2" />
      ) : (
        <h2>{copy.codex.unwrittenDay}</h2>
      )}
      {facts?.titleEn ? <p className="muted">{facts.titleEn}</p> : null}
      {day.place ? (
        <p className="codex__place" lang="de">{day.place}</p>
      ) : (
        <p className="muted">{copy.codex.noPlaceListed}</p>
      )}
      {day.people.length ? (
        <p lang="de">{day.people.join(", ")}</p>
      ) : (
        <p className="muted">{copy.codex.noOneListed}</p>
      )}
      {facts?.mission ? (
        <p className="rack__mission"><b>{copy.journey.mission}</b> {facts.mission}</p>
      ) : null}
      {facts?.summary ? <p className="muted">{facts.summary}</p> : null}
      {!day.written ? <p>{copy.codex.unwrittenDay}</p> : null}
      {known && day.written && facts?.state === "locked" ? <p>{copy.codex.ahead}</p> : null}
      {canOpen ? (
        <button type="button" className="btn" onClick={() => onOpen(day.day)}>
          {copy.codex.openDay}
        </button>
      ) : null}
    </aside>
  );
}

function WordGrid({ words, filtering }: { words: CodexWord[]; filtering: boolean }) {
  if (!words.length) {
    return <p className="muted codex__empty">{filtering ? copy.codex.noMatch : copy.codex.wordsEmpty}</p>;
  }
  return (
    <div className="codex__grid">
      {words.map((word) => (
        <button key={word.lemma} type="button"
                className={`codex__chip ${genderClass(word.gender)}`}
                onClick={() => void speak(word.lemma, { rate: 0.85 })}>
          <b lang="de">{word.gender ? `${word.gender} ${word.lemma}` : word.lemma}</b>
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

function GrammarList({ points, filtering }: { points: GrammarPoint[]; filtering: boolean }) {
  if (!points.length) {
    return <p className="muted codex__empty">{filtering ? copy.codex.noMatch : copy.codex.grammarEmpty}</p>;
  }
  return (
    <ul className="codex__list">
      {points.map((point) => (
        <li key={point.id} className={point.locked ? "is-locked" : point.started ? "is-started" : ""}>
          <b>{point.name}</b>
          <span>{point.level}{point.locked ? ` · ${copy.codex.neverSeen}` : point.stability_days
            ? ` · ${copy.codex.stableFor(point.stability_days)}` : ""}</span>
        </li>
      ))}
    </ul>
  );
}

function PeoplePane({
  people, days, query, onJump,
}: {
  people: CodexPerson[];
  days: CodexDay[];
  query: string;
  onJump: (day: number) => void;
}) {
  const shownPeople = people.filter((person) => personMatches(query, person));
  const shownDays = days.filter((day) => dayMatches(query, day));
  if (!people.length) return <Unwritten />;
  return (
    <>
      <section>
        <h2 className="codex__section">{copy.codex.cast}</h2>
        {shownPeople.length === 0 ? <p className="muted codex__empty">{copy.codex.noMatch}</p> : (
          <ul className="codex__list">
            {shownPeople.map((person) => (
              <PersonRow key={person.id} person={person} days={days} onJump={onJump} />
            ))}
          </ul>
        )}
      </section>
      <DayRoster days={shownDays} mode="people" filtering={query.trim() !== ""} />
    </>
  );
}

function PersonRow({
  person, days, onJump,
}: {
  person: CodexPerson;
  days: CodexDay[];
  onJump: (day: number) => void;
}) {
  const appearances = days.filter((day) => day.written && day.people.includes(person.name));
  return (
    <li className={person.unlocked ? "" : "is-locked"}>
      <b lang={person.unlocked ? "de" : undefined}>{person.unlocked ? person.name : "???"}</b>
      <span>
        {person.unlocked ? person.role : copy.codex.neverSeen}
        {" · "}
        {person.unlocked ? copy.codex.fromDay(person.first_day) : copy.codex.listedFor(person.first_day)}
      </span>
      {person.unlocked && person.about ? <p className="codex__about">{person.about}</p> : null}
      {appearances.length ? (
        <p className="codex__appear">
          <span>{copy.codex.appearsOn}</span>
          {appearances.map((day) => (
            <button key={day.day} type="button" className="codex__chipbtn"
                    onClick={() => onJump(day.day)}>
              {copy.codex.day(day.day)}
            </button>
          ))}
        </p>
      ) : null}
    </li>
  );
}

function PlacesPane({
  places, days, query, onJump,
}: {
  places: CodexPlace[];
  days: CodexDay[];
  query: string;
  onJump: (day: number) => void;
}) {
  const shownPlaces = places.filter((place) => placeMatches(query, place));
  const shownDays = days.filter((day) => dayMatches(query, day));
  if (!places.length) return <Unwritten />;
  return (
    <>
      <section>
        <h2 className="codex__section">{copy.codex.locations}</h2>
        {shownPlaces.length === 0 ? <p className="muted codex__empty">{copy.codex.noMatch}</p> : (
          <ul className="codex__list">
            {shownPlaces.map((place) => {
              const appearances = days.filter((day) => day.written && day.place === place.name);
              return (
                <li key={place.id} className={place.unlocked ? "" : "is-locked"}>
                  <b lang={place.unlocked ? "de" : undefined}>{place.unlocked ? place.name : "???"}</b>
                  <span>
                    {place.unlocked ? copy.codex.fromDay(place.first_day) : `${copy.codex.neverSeen} · ${copy.codex.listedFor(place.first_day)}`}
                  </span>
                  {place.unlocked && place.about ? <p className="codex__about">{place.about}</p> : null}
                  {appearances.length ? (
                    <p className="codex__appear">
                      <span>{copy.codex.appearsOn}</span>
                      {appearances.map((day) => (
                        <button key={day.day} type="button" className="codex__chipbtn"
                                onClick={() => onJump(day.day)}>
                          {copy.codex.day(day.day)}
                        </button>
                      ))}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <DayRoster days={shownDays} mode="places" filtering={query.trim() !== ""} />
    </>
  );
}

function Unwritten() {
  return (
    <div className="codex__empty">
      <p>{copy.codex.unwritten}</p>
      <p className="codex__build">{copy.codex.buildHint}</p>
    </div>
  );
}

function DayRoster({
  days, mode, filtering,
}: {
  days: CodexDay[];
  mode: "people" | "places";
  filtering: boolean;
}) {
  return (
    <section className="codex__days" aria-label={copy.codex.byDay}>
      <h2 className="codex__section">{filtering ? copy.codex.showing(days.length) : copy.codex.byDay}</h2>
      {days.length === 0 ? <p className="muted codex__empty">{copy.codex.noMatch}</p> : (
        <ul className="codex__list">
          {days.map((day) => (
            <li key={day.day} className={day.written ? "" : "is-locked"}>
              <b>{copy.codex.day(day.day)}{day.title ? ` · ${day.title}` : ""}</b>
              <span lang={day.written ? "de" : undefined}>
                {!day.written
                  ? copy.codex.unwrittenDay
                  : mode === "places"
                    ? (day.place || copy.codex.neverSeen)
                    : (day.people.length ? day.people.join(", ") : copy.codex.neverSeen)}
              </span>
              {day.written && mode === "people" && day.place ? (
                <p className="codex__about" lang="de">{day.place}</p>
              ) : null}
              {day.written && mode === "places" && day.people.length ? (
                <p className="codex__about" lang="de">{day.people.join(", ")}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** ß and ss match each other. Fold both sides; displaying either is unchanged. */
function fold(value: string): string {
  return value.toLocaleLowerCase("de").replaceAll("ß", "ss");
}

function dayMatches(query: string, day: CodexDay): boolean {
  const needle = query.trim();
  if (!needle) return true;
  if (/^\d+$/.test(needle)) return String(day.day) === needle;
  const hay = fold([day.title ?? "", day.place, ...day.people].join("\n"));
  return hay.includes(fold(needle));
}

function personMatches(query: string, person: CodexPerson): boolean {
  const needle = fold(query.trim());
  if (!needle) return true;
  return fold([person.name, person.role, person.about].join("\n")).includes(needle);
}

function placeMatches(query: string, place: CodexPlace): boolean {
  const needle = fold(query.trim());
  if (!needle) return true;
  return fold([place.name, place.about].join("\n")).includes(needle);
}

function wordMatches(query: string, word: CodexWord): boolean {
  const needle = fold(query.trim());
  if (!needle) return true;
  return fold(`${word.lemma}\n${word.en ?? ""}`).includes(needle);
}

function pointMatches(query: string, point: GrammarPoint): boolean {
  const needle = fold(query.trim());
  if (!needle) return true;
  return fold(`${point.name}\n${point.level}\n${point.description}`).includes(needle);
}

function dayLabel(day: CodexDay): string {
  if (!day.written) return `${copy.codex.day(day.day)}. ${copy.codex.unwrittenDay}`;
  const title = day.title || day.place;
  return title ? `${copy.codex.day(day.day)}. ${title}` : copy.codex.day(day.day);
}

function groupDays(days: CodexDay[], acts: Act[]): DayGroup[] {
  if (!acts.length) {
    const groups: DayGroup[] = [];
    for (let start = 1; start <= 60; start += 10) {
      const slice = days.filter((day) => day.day >= start && day.day <= start + 9);
      if (slice.length) {
        groups.push({
          key: `band-${start}`,
          label: copy.codex.daySpan(start, start + 9),
          days: slice,
        });
      }
    }
    const outside = days.filter((day) => day.day < 1 || day.day > 60);
    if (outside.length) groups.push({ key: "rest", label: copy.codex.byDay, days: outside });
    return groups;
  }
  const covered = new Set<number>();
  const groups: DayGroup[] = acts.flatMap((act) => {
    const slice = days.filter((day) => day.day >= act.from_day && day.day <= act.to_day);
    for (const day of slice) covered.add(day.day);
    if (!slice.length) return [];
    return [{
      key: `act-${act.id}`,
      id: `codex-act-${act.id}`,
      label: copy.journey.act(act.id, act.name),
      days: slice,
    }];
  });
  const rest = days.filter((day) => !covered.has(day.day));
  if (rest.length) groups.push({ key: "rest", label: copy.codex.byDay, days: rest });
  return groups;
}

function todayOf(index: StoryIndex): number | null {
  const today = Object.entries(index.byDay).find(([, facts]) => facts.state === "today");
  return today ? Number(today[0]) : null;
}

function indexFrom(journey: Journey): StoryIndex {
  const byDay: Record<number, DayFacts> = {};
  for (const day of journey.days) {
    byDay[day.day] = {
      state: day.state,
      titleEn: day.title_en,
      mission: day.mission,
      summary: day.summary,
      checkpoint: day.checkpoint,
    };
  }
  return { acts: journey.acts, byDay };
}
