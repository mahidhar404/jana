import { useEffect, useRef, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { canListen, listen, speak } from "@/lib/speech";
import { GermanText } from "@/ui/GermanText";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";
import { bodyOf, Head, TeilTabs, useTeil } from "./shared";

export function Speaking({ day }: { day?: number }) {
  const setTapped = useApp((s) => s.setTapped);
  const [teil, setTeil] = useState(3);
  const { task, failed, retry } = useTeil<Record<string, unknown>>("sprechen", teil, day);
  const [said, setSaid] = useState("");
  const [listening, setListening] = useState(false);
  const [grade, setGrade] = useState<Record<string, unknown> | null>(null);
  const recognition = useRef<ReturnType<typeof listen>>(null);
  useEffect(() => { setSaid(""); setGrade(null); }, [teil, day]);

  if (failed) return <><TeilTabs value={teil} onChange={setTeil} count={3} /><LoadFailed onRetry={retry} /></>;
  if (failed) {
    return <><TeilTabs value={teil} onChange={setTeil} count={3} /><LoadFailed onRetry={retry} /></>;
  }
  if (!task) return <><TeilTabs value={teil} onChange={setTeil} count={3} /><Loading /></>;
  const body = bodyOf(task);
  const prompt = String(body.prompt ?? body.presentation ?? body.topic ?? body.scenario ?? "");

  const toggle = () => {
    if (listening) { recognition.current?.stop(); return; }
    recognition.current = listen({
      onPartial: setSaid, onFinal: setSaid,
      onEnd: () => setListening(false), onError: () => setListening(false),
    });
    if (recognition.current) setListening(true);
  };

  return (
    <>
      <TeilTabs value={teil} onChange={setTeil} count={3} />
      <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
        <GermanText text={prompt} onWord={setTapped} />
        <p className="muted">{String(body.instruction_en ?? body.en ?? "")}</p>
        <button type="button" className="btn btn--ghost"
                onClick={() => void speak(prompt)}>{copy.codex.tapToHear}</button>
        <div className="row">
          {canListen() ? (
            <button type="button" className={`mic ${listening ? "is-live" : ""}`}
                    onClick={toggle}>{copy.episode.speak}</button>
          ) : null}
          <input className="field" value={said} placeholder={copy.episode.placeholder}
                 onChange={(e) => setSaid(e.target.value)} />
        </div>
        <div className="row">
          <button type="button" className="btn" disabled={!said.trim()}
                  onClick={async () => setGrade(
                    await api.sprechenGrade({ response: said, prompt, teil }) as unknown as Record<string, unknown>,
                  )}>
            {copy.exam.submit}
          </button>
        </div>
        {grade && !grade.error ? (
          <div style={{ marginTop: 16 }}>
            <div className="scorebox scorebox--total" style={{ display: "inline-block" }}>
              <div className="scorebox__n">
                {String(grade.score ?? grade.total ?? "")}
                <small>/{String(grade.max ?? 20)}</small>
              </div>
            </div>
            {grade.good ? <p className="ok">{String(grade.good)}</p> : null}
            {grade.fix ? <p className="warn">{String(grade.fix)}</p> : null}
            {grade.model_answer ? (
              <div className="taskbox">
                <GermanText text={String(grade.model_answer)} onWord={setTapped} />
              </div>
            ) : null}
          </div>
        ) : null}
      </Head>
    </>
  );
}
