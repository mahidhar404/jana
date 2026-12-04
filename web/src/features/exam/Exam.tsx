import { useState } from "react";
import { copy } from "@/lib/copy";
import { Listening } from "./Listening";
import { Reading } from "./Reading";
import { Speaking } from "./Speaking";
import { Writing } from "./Writing";

const MODULES = [
  { id: "lesen" as const, en: copy.modules.reading, de: copy.modules.readingDe },
  { id: "hoeren" as const, en: copy.modules.listening, de: copy.modules.listeningDe },
  { id: "schreiben" as const, en: copy.modules.writing, de: copy.modules.writingDe },
  { id: "sprechen" as const, en: copy.modules.speaking, de: copy.modules.speakingDe },
];

export function Exam({ day }: { day?: number }) {
  const [modul, setModul] = useState<(typeof MODULES)[number]["id"]>("lesen");
  return (
    <div className="examhub">
      <header className="rack__head">
        <p className="reise__kicker">{copy.exam.title}</p>
        <h1 className="reise__title">{copy.exam.modulesTitle}</h1>
        <p className="sub"><b>{copy.exam.passMark}.</b> {copy.exam.lead}</p>
      </header>
      <div className="teiltabs">
        {MODULES.map((m) => (
          <button key={m.id} type="button"
                  className={`teiltab ${modul === m.id ? "is-active" : ""}`}
                  onClick={() => setModul(m.id)}>
            {m.en} ({m.de})
          </button>
        ))}
      </div>
      {modul === "lesen" ? <Reading day={day} /> : null}
      {modul === "hoeren" ? <Listening day={day} /> : null}
      {modul === "schreiben" ? <Writing day={day} /> : null}
      {modul === "sprechen" ? <Speaking day={day} /> : null}
    </div>
  );
}
