import { useEffect, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { loadGlossary } from "@/lib/glossary";
import type { ActivityKind, Codex as CodexData, DayDetail, Journey } from "@/lib/types";
import { Codex } from "@/features/codex/Codex";
import { ActivityRack } from "@/features/day/ActivityRack";
import { Episode } from "@/features/episode/Episode";
import { Checkpoint } from "@/features/exam/Checkpoint";
import { Exam } from "@/features/exam/Exam";
import { Listening } from "@/features/exam/Listening";
import { Reading } from "@/features/exam/Reading";
import { Speaking } from "@/features/exam/Speaking";
import { Writing } from "@/features/exam/Writing";
import { Grammar } from "@/features/grammar/Grammar";
import { JourneyMap } from "@/features/journey/JourneyMap";
import { Me } from "@/features/me/Me";
import { Shell } from "@/features/shell/Shell";
import { Flashcards } from "@/features/vocab/Flashcards";
import { LoadFailed } from "@/ui/LoadFailed";
import { WordCard } from "@/ui/WordCard";

export default function App() {
  const route = useApp((s) => s.route);
  const tapped = useApp((s) => s.tapped);
  const setTapped = useApp((s) => s.setTapped);
  const setDay = useApp((s) => s.setDay);

  const [journey, setJourney] = useState<Journey | null>(null);
  const [detail, setDetail] = useState<DayDetail | null>(null);
  const [book, setBook] = useState<CodexData | null>(null);
  const [journeyFailed, setJourneyFailed] = useState(false);
  const [detailFailed, setDetailFailed] = useState(false);
  const [bookFailed, setBookFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => { void loadGlossary(); }, []);

  useEffect(() => {
    if (route.name !== "journey") return;
    let live = true;
    setJourneyFailed(false);
    api.journey().then((next) => { if (live) setJourney(next); })
      .catch(() => { if (live) setJourneyFailed(true); });
    return () => { live = false; };
  }, [route.name, attempt]);

  useEffect(() => {
    if (route.name !== "day") return;
    let live = true;
    setDetail(null);
    setDetailFailed(false);
    setDay(route.day);
    api.day(route.day).then((next) => { if (live) setDetail(next); })
      .catch(() => { if (live) setDetailFailed(true); });
    return () => { live = false; };
  }, [route, setDay, attempt]);

  useEffect(() => {
    if (route.name !== "codex") return;
    let live = true;
    setBook(null);
    setBookFailed(false);
    api.codex().then((next) => { if (live) setBook(next); })
      .catch(() => { if (live) setBookFailed(true); });
    return () => { live = false; };
  }, [route.name, attempt]);

  const retry = () => setAttempt((n) => n + 1);

  return (
    <Shell>
      {route.name === "journey" ? (
        journeyFailed ? <LoadFailed onRetry={retry} /> : <JourneyMap journey={journey} />
      ) : null}
      {route.name === "day" ? (
        detailFailed ? <LoadFailed onRetry={retry} /> : <ActivityRack detail={detail} />
      ) : null}
      {route.name === "episode" ? <Episode day={route.day} /> : null}
      {route.name === "activity" ? <Activity day={route.day} kind={route.kind} /> : null}
      {route.name === "codex" ? (
        bookFailed ? <LoadFailed onRetry={retry} /> : <Codex book={book} />
      ) : null}
      {route.name === "exam" ? <Exam /> : null}
      {route.name === "me" ? <Me /> : null}
      {tapped ? <WordCard word={tapped} onClose={() => setTapped(null)} /> : null}
    </Shell>
  );
}

function Activity({ day, kind }: { day: number; kind: ActivityKind }) {
  switch (kind) {
    case "vocabulary": return <Flashcards day={day} />;
    case "due": return <Flashcards />;
    case "grammar": return <Grammar day={day} />;
    case "listening": return <Listening day={day} />;
    case "reading": return <Reading day={day} />;
    case "writing": return <Writing day={day} />;
    case "speaking": return <Speaking day={day} />;
    case "checkpoint": return <Checkpoint day={day} />;
    case "episode": return <Episode day={day} />;
  }
}
