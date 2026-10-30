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
import { WordCard } from "@/ui/WordCard";

export default function App() {
  const route = useApp((s) => s.route);
  const tapped = useApp((s) => s.tapped);
  const setTapped = useApp((s) => s.setTapped);
  const setDay = useApp((s) => s.setDay);

  const [journey, setJourney] = useState<Journey | null>(null);
  const [detail, setDetail] = useState<DayDetail | null>(null);
  const [book, setBook] = useState<CodexData | null>(null);

  useEffect(() => { void loadGlossary(); }, []);

  useEffect(() => {
    if (route.name === "journey") {
      api.journey().then(setJourney).catch(() => setJourney(null));
    }
  }, [route.name]);

  useEffect(() => {
    if (route.name === "day") {
      setDetail(null);
      setDay(route.day);
      api.day(route.day).then(setDetail).catch(() => setDetail(null));
    }
  }, [route, setDay]);

  useEffect(() => {
    if (route.name === "codex") {
      setBook(null);
      api.codex().then(setBook).catch(() => setBook(null));
    }
  }, [route.name]);

  return (
    <Shell>
      {route.name === "journey" ? <JourneyMap journey={journey} /> : null}
      {route.name === "day" ? <ActivityRack detail={detail} /> : null}
      {route.name === "episode" ? <Episode day={route.day} /> : null}
      {route.name === "activity" ? <Activity day={route.day} kind={route.kind} /> : null}
      {route.name === "codex" ? <Codex book={book} /> : null}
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
