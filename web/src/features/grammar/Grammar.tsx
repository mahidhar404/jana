import { useCallback, useEffect, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { speak } from "@/lib/speech";
import type { GrammarPoint, GrammarResult, GrammarShape, GrammarTask } from "@/lib/types";
import { GermanText } from "@/ui/GermanText";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";

const SHAPES: GrammarShape[] = ["cloze", "transform", "choose", "order"];
const LABEL: Record<GrammarShape, string> = {
  cloze: copy.grammar.cloze,
  transform: copy.grammar.transform,
  choose: copy.grammar.choose,
  order: copy.grammar.order,
};

interface Token { word: string; index: number }

/**
 * Four shapes, scheduled like vocabulary. The map on the left is the point:
 * a greyed-out Adjektivdeklination until Dativ is done teaches the
 * dependency better than a warning.
 */
export function Grammar({ day }: { day?: number }) {
  const setTapped = useApp((s) => s.setTapped);
  const [points, setPoints] = useState<GrammarPoint[] | null>(null);
  const [task, setTask] = useState<GrammarTask | null>(null);
  const [shape, setShape] = useState<GrammarShape>("cloze");
  const [answer, setAnswer] = useState("");
  const [picked, setPicked] = useState<Token[]>([]);
  const [result, setResult] = useState<GrammarResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [pointsFailed, setPointsFailed] = useState(false);
  const [taskFailed, setTaskFailed] = useState(false);

  const refresh = useCallback(() => {
    setPointsFailed(false);
    api.grammarProgress().then((list) => { setPoints(list); setPointsFailed(false); })
      .catch(() => setPointsFailed(true));
  }, []);
  useEffect(refresh, [refresh]);

  const open = useCallback(async (pointId: number | null) => {
    setBusy(true); setTask(null); setResult(null);
    setAnswer(""); setPicked([]); setShape("cloze");
    try {
      setTask(pointId ? await api.grammarPoint(pointId, day) : await api.grammarNext(day));
      setTaskFailed(false);
    } catch {
      setTask(null);
      setTaskFailed(true);
    } finally {
      setBusy(false);
    }
  }, [day]);

  useEffect(() => { void open(null); }, [open]);

  const body = task?.body?.[shape];

  const submit = async () => {
    if (!task || !body) return;
    const response = shape === "order" ? picked.map((t) => t.word).join(" ") : answer;
    setResult(await api.grammarAnswer({ exercise_id: task.exercise_id, shape, response }));
    refresh();
  };

  const nextShape = () => {
    const i = SHAPES.indexOf(shape);
    if (i < SHAPES.length - 1) {
      setShape(SHAPES[i + 1]!); setAnswer(""); setPicked([]); setResult(null);
    } else {
      void open(null);
    }
  };

  if (pointsFailed) return <LoadFailed onRetry={refresh} />;

  return (
    <div className="grammar">
      <aside className="gmap">
        <h3 className="gmap__title">{copy.grammar.title}</h3>
        {!points ? <span className="spin" /> : points.map((point) => (
          <button key={point.id} type="button"
                  title={point.locked ? copy.grammar.needsFirst(point.requires ?? "") : point.description}
                  className={`gpoint ${point.locked ? "is-locked" : ""} ${
                    task?.point?.id === point.id ? "is-current" : ""} ${
                    point.reps >= 3 ? "is-known" : point.started ? "is-started" : ""}`}
                  disabled={point.locked || busy}
                  onClick={() => void open(point.id)}>
            <span className="gpoint__lvl">{point.level}</span>
            <span className="gpoint__name">{point.name}</span>
            {point.locked ? <span className="gpoint__lock">○</span>
              : point.reps >= 3 ? <span className="gpoint__tick">✓</span> : null}
          </button>
        ))}
      </aside>

      <section className="gwork">
        {taskFailed ? <LoadFailed onRetry={() => void open(null)} /> : busy || !task?.point ? (
          <Loading />
        ) : (
          <div className="panel">
            <p className="anchor" style={{ marginBottom: 12 }}>
              {task.point.level} · {task.point.name}
            </p>
            <p className="sub">{task.point.description}</p>
            {task.point.lesson ? (
              <p className="gvideo">
                {copy.grammar.inYourCourse}: <b>{task.point.lesson.section}</b>
                <span className="muted"> — {task.point.lesson.course}</span>
              </p>
            ) : null}

            <div className="teiltabs" style={{ padding: "14px 0 6px" }}>
              {SHAPES.map((s) => (
                <button key={s} type="button"
                        className={`teiltab ${shape === s ? "is-active" : ""}`}
                        onClick={() => {
                          setShape(s); setAnswer(""); setPicked([]); setResult(null);
                        }}>
                  {LABEL[s]}
                </button>
              ))}
            </div>

            {body ? (
              <Exercise shape={shape} body={body} answer={answer} setAnswer={setAnswer}
                        picked={picked} setPicked={setPicked} result={result}
                        onWord={setTapped} />
            ) : null}

            <div className="row">
              {!result ? (
                <button type="button" className="btn" onClick={() => void submit()}
                        disabled={shape === "order" ? !picked.length : !answer.trim()}>
                  {copy.exam.check}
                </button>
              ) : (
                <>
                  <span className={result.correct ? "ok" : "warn"}>
                    {result.correct ? copy.exam.correct : copy.exam.expected(result.expected)}
                    {result.note ? ` — ${result.note}` : ""}
                  </span>
                  <button type="button" className="btn" onClick={nextShape}>
                    {SHAPES.indexOf(shape) < 3 ? copy.exam.continue : copy.exam.nextPoint}
                  </button>
                </>
              )}
            </div>
            {result?.why ? <p className="gwhy">{result.why}</p> : null}
            {result?.due_at ? (
              <p className="muted" style={{ fontSize: 12, marginTop: 10 }}>
                {copy.vocab.nextReview(new Date(result.due_at).toLocaleDateString())}
                {result.stability_days ? ` · ${copy.grammar.stability(result.stability_days)}` : ""}
              </p>
            ) : null}
          </div>
        )}
      </section>
    </div>
  );
}

type DrillBody = {
  sentence?: string;
  instruction_de?: string;
  instruction_en?: string;
  options?: string[];
  words?: string[];
};

function Exercise({
  shape, body, answer, setAnswer, picked, setPicked, result, onWord,
}: {
  shape: GrammarShape;
  body: DrillBody;
  answer: string;
  setAnswer: (s: string) => void;
  picked: Token[];
  setPicked: (t: Token[]) => void;
  result: GrammarResult | null;
  onWord?: (w: string) => void;
}) {
  if (shape === "cloze") {
    const sentence = String(body.sentence ?? "");
    const [before, after] = sentence.split("___");
    return (
      <div className="gex">
        <p className="de" lang="de">
          {before}
          <input className="gap" value={answer} disabled={Boolean(result)}
                 placeholder="…" onChange={(e) => setAnswer(e.target.value)} />
          {after}
        </p>
      </div>
    );
  }
  if (shape === "transform") {
    return (
      <div className="gex">
        <GermanText text={String(body.sentence ?? "")} onWord={onWord} />
        <p className="ginstr">
          {String(body.instruction_de ?? "")}
          {body.instruction_en ? (
            <span className="ginstr__en">{String(body.instruction_en)}</span>
          ) : null}
        </p>
        <input className="field" value={answer} disabled={Boolean(result)}
               placeholder={copy.grammar.yourRewrite}
               onChange={(e) => setAnswer(e.target.value)} />
      </div>
    );
  }
  if (shape === "choose") {
    const options = body.options ?? [];
    const expected = result?.expected;
    return (
      <div className="gex">
        {options.map((option) => (
          <button key={option} type="button" disabled={Boolean(result)}
                  className={`optbtn ${result
                    ? (option === expected ? "is-right"
                      : option === answer ? "is-wrong" : "")
                    : answer === option ? "is-on" : ""}`}
                  onClick={() => setAnswer(option)}>
            {option}
          </button>
        ))}
      </div>
    );
  }
  const words = (body.words ?? []).map((word, index) => ({ word, index }));
  const used = new Set(picked.map((t) => t.index));
  return (
    <div className="gex">
      <div className="orderline">
        {picked.length ? picked.map((token) => (
          <button key={token.index} type="button" className="chip" disabled={Boolean(result)}
                  onClick={() => setPicked(picked.filter((t) => t.index !== token.index))}>
            {token.word}
          </button>
        )) : <span className="muted">{copy.grammar.tapWords}</span>}
      </div>
      <div className="pool">
        {words.filter((t) => !used.has(t.index)).map((token) => (
          <button key={token.index} type="button" className="chip chip--pool"
                  disabled={Boolean(result)}
                  onClick={() => setPicked([...picked, token])}>
            {token.word}
          </button>
        ))}
      </div>
      {result ? (
        <button type="button" className="btn btn--ghost" style={{ marginTop: 10 }}
                onClick={() => void speak(result.expected)}>
          {copy.grammar.rightAnswer}
        </button>
      ) : null}
    </div>
  );
}
