import { useEffect, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { SchreibenScore } from "@/lib/types";
import { GermanText } from "@/ui/GermanText";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";
import { bodyOf, Head, TeilTabs, useTeil } from "./shared";

export function Writing({ day }: { day?: number }) {
  const setTapped = useApp((s) => s.setTapped);
  const [teil, setTeil] = useState(3);
  const { task, failed, retry } = useTeil<Record<string, unknown>>("schreiben", teil, day);
  const [text, setText] = useState("");
  const [grade, setGrade] = useState<SchreibenScore | null>(null);
  const [grading, setGrading] = useState(false);
  useEffect(() => { setText(""); setGrade(null); }, [teil, day]);

  if (failed) return <><TeilTabs value={teil} onChange={setTeil} count={3} /><LoadFailed onRetry={retry} /></>;
  if (failed) {
    return <><TeilTabs value={teil} onChange={setTeil} count={3} /><LoadFailed onRetry={retry} /></>;
  }
  if (!task) return <><TeilTabs value={teil} onChange={setTeil} count={3} /><Loading /></>;
  const body = bodyOf(task);
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const target = Number(body.words ?? (teil === 3 ? 40 : 80));
  const points = (body.points as string[] | undefined) ?? (body.must_cover as string[] | undefined) ?? [];

  return (
    <>
      <TeilTabs value={teil} onChange={setTeil} count={3} />
      <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
        <div className="taskbox">
          <GermanText text={String(body.instruction_de ?? body.task ?? "")} onWord={setTapped} />
          <p className="muted">{String(body.instruction_en ?? body.en ?? "")}</p>
        </div>
        {points.length ? (
          <ul className="checklist">
            {points.map((point) => (
              <li key={point}>○ {point}</li>
            ))}
          </ul>
        ) : null}
        <p className="muted">
          {copy.exam.wordTarget(target)} · {body.register === "Sie" ? copy.exam.registerSie
            : body.register === "du" ? copy.exam.registerDu : ""}
        </p>
        <textarea className="field field--area" value={text}
                  placeholder={copy.exam.coverAll}
                  onChange={(e) => setText(e.target.value)} />
        <div className="row">
          <button type="button" className="btn" disabled={grading || words < 8}
                  onClick={async () => {
                    setGrading(true);
                    try { setGrade(await api.schreibenGrade({ response: text, teil })); }
                    finally { setGrading(false); }
                  }}>
            {grading ? copy.status.generating : copy.exam.submit}
          </button>
          <span className={words >= target ? "ok" : "muted"}>
            {words} / {target}
          </span>
        </div>
        {grade ? <Rubric grade={grade} onWord={setTapped} /> : null}
      </Head>
    </>
  );
}

function Rubric({ grade, onWord }: { grade: SchreibenScore; onWord: (w: string) => void }) {
  const criteria: [keyof SchreibenScore, string][] = [
    ["erfuellung", "Task"], ["kohaerenz", "Coherence"],
    ["wortschatz", "Vocabulary"], ["strukturen", "Structures"],
  ];
  return (
    <div style={{ marginTop: 20 }}>
      <div className="scoregrid">
        {criteria.map(([key, label]) => (
          <div key={key} className="scorebox">
            <div className="scorebox__n">{Number(grade[key] ?? 0)}<small>/5</small></div>
            <div className="wordcard__pos">{label}</div>
          </div>
        ))}
        <div className="scorebox scorebox--total">
          <div className="scorebox__n">{grade.total}<small>/20</small></div>
          <div className="wordcard__pos">{copy.exam.total}</div>
        </div>
      </div>
      {(grade.fixes ?? []).map((fix, i) => (
        <p key={i} className="fixline">
          <span className="was">{fix.was}</span> → <span className="now">{fix.now}</span>
          <br /><span className="muted">{fix.why}</span>
        </p>
      ))}
    </div>
  );
}
