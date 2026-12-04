import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";
import { bodyOf, Choices, englishAt, Head, lineOf, Sentences, TeilTabs, useTeil } from "./shared";

type Choice = string | { de?: string; text?: string; en?: string };

function choiceOf(option: Choice): { de: string; en?: string } {
  if (typeof option === "string") return { de: option };
  return { de: option.de ?? option.text ?? "", en: option.en };
}

export function Reading({
  day, lockTeil, frozen, onScore,
}: {
  day?: number;
  lockTeil?: number;
  frozen?: boolean;
  onScore?: (s: { got: number; total: number }) => void;
}) {
  const setTapped = useApp((s) => s.setTapped);
  const [teil, setTeil] = useState(lockTeil ?? 3);
  const { task, failed, retry } = useTeil<Record<string, unknown>>("lesen", teil, day);
  return (
    <>
      <TeilTabs value={teil} onChange={setTeil} count={5}
                locked={lockTeil != null || frozen} />
      {failed ? <LoadFailed onRetry={retry} /> : !task ? <Loading /> : teil === 3 ? (
        <Matching task={task} day={day} onWord={setTapped}
                  frozen={frozen} onScore={onScore} />
      ) : teil === 4 ? <Stances task={task} day={day} onWord={setTapped} />
        : teil === 5 ? <Rules task={task} day={day} onWord={setTapped} />
        : <Passage task={task} day={day} onWord={setTapped} />}
    </>
  );
}

function Matching({ task, day, onWord, frozen, onScore }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
  frozen?: boolean;
  onScore?: (s: { got: number; total: number }) => void;
}) {
  const body = bodyOf(task);
  const ads = (body.ads as ({ key: string } & Shown)[] | undefined) ?? [];
  const situations = (body.situations as (Shown & { answer?: string })[] | undefined) ?? [];
  const itemIds = (body.item_ids as number[] | undefined) ?? [];
  const [picked, setPicked] = useState<Record<number, string>>({});
  const [checked, setChecked] = useState(false);
  const pickedRef = useRef(picked);
  pickedRef.current = picked;
  const logged = useRef(false);

  const submit = useCallback((current: Record<number, string>) => {
    if (logged.current) return;
    logged.current = true;
    setChecked(true);
    const got = situations.filter((s, i) => current[i] === s.answer).length;
    onScore?.({ got, total: situations.length });
    for (const [i, s] of situations.entries()) {
      void api.lesenAnswer({
        response: current[i] ?? "",
        reference: s.answer ?? "",
        item_ids: itemIds,
        teil: 3,
      });
    }
  }, [situations, itemIds, onScore]);

  useEffect(() => {
    if (frozen) submit(pickedRef.current);
  }, [frozen, submit]);

  const score = situations.filter((s, i) => picked[i] === s.answer).length;
  const locked = checked || Boolean(frozen);

  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <div className="ads">
        {ads.map((ad) => (
          <div key={ad.key} className="ad">
            <span className="ad__key">{ad.key}</span>
            <Sentences text={ad.de ?? ad.text ?? ""} en={ad.en} translation={ad.translation}
                       lines={ad.lines} onWord={onWord} />
          </div>
        ))}
      </div>
      <div className="situations">
        {situations.map((situation, index) => {
          const right = picked[index] === situation.answer;
          return (
            <div key={index} className={`situation ${checked ? (right ? "is-right" : "is-wrong") : ""}`}>
              <Sentences text={situation.de ?? situation.text ?? ""} en={situation.en}
                         translation={situation.translation} lines={situation.lines} onWord={onWord} />
              <div className="keys">
                {[...ads.map((a) => a.key), "x"].map((key) => (
                  <button key={key} type="button" disabled={locked}
                          className={`key ${picked[index] === key ? "is-on" : ""} ${
                            checked && key === situation.answer ? "is-answer" : ""}`}
                          onClick={() => setPicked((p) => ({ ...p, [index]: key }))}>
                    {key}
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <div className="row">
        {!checked ? (
          <button type="button" className="btn"
                  disabled={Object.keys(picked).length < situations.length || Boolean(frozen)}
                  onClick={() => submit(picked)}>{copy.exam.check}</button>
        ) : (
          <span className={score === situations.length ? "ok" : "warn"}>
            {score} / {situations.length}
          </span>
        )}
        <span className="muted">{copy.exam.matchOne}</span>
      </div>
    </Head>
  );
}

function Stances({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const opinions = (body.opinions as (Shown & { who?: string; name?: string; stance?: string })[] | undefined) ?? [];
  const heading = String(body.question || body.topic || "");
  const [picked, setPicked] = useState<Record<number, string>>({});
  const [checked, setChecked] = useState(false);
  const score = opinions.filter((o, i) => picked[i] === o.stance).length;
  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <Sentences text={heading} en={body.en} translation={body.translation} lines={body.lines}
                 onWord={onWord} />
      {opinions.map((opinion, index) => (
        <div key={index} className={`opinion ${checked
          ? (picked[index] === opinion.stance ? "is-right" : "is-wrong") : ""}`}>
          <span className="opinion__name">{opinion.who ?? opinion.name}</span>
          <Sentences text={opinion.de ?? opinion.text ?? ""} en={opinion.en}
                     translation={opinion.translation} lines={opinion.lines} onWord={onWord} />
          <div className="keys">
            {(["dafür", "dagegen"] as const).map((stance) => (
              <button key={stance} type="button" disabled={checked}
                      className={`key key--wide ${picked[index] === stance ? "is-on" : ""} ${
                        checked && stance === opinion.stance ? "is-answer" : ""}`}
                      onClick={() => setPicked((p) => ({ ...p, [index]: stance }))}>
                <span lang="de">{stance}</span>
                <span className="line__en" lang="en">{stance === "dafür" ? "for" : "against"}</span>
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="row">
        {!checked ? (
          <button type="button" className="btn"
                  disabled={Object.keys(picked).length < opinions.length}
                  onClick={() => setChecked(true)}>{copy.exam.check}</button>
        ) : <span className={score === opinions.length ? "ok" : "warn"}>
              {score} / {opinions.length}</span>}
      </div>
    </Head>
  );
}

function Rules({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const rules = (body.rules as unknown[] | undefined) ?? [];
  const questions = (body.questions as (Shown & { options?: unknown; options_en?: unknown; answer?: string })[] | undefined) ?? [];
  const [picked, setPicked] = useState<Record<number, string>>({});
  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <div className="rules">
        <ol>{rules.map((rule, i) => {
          const line = lineOf(rule, englishAt(body.rules_en, i));
          return (
            <li key={i}><Sentences text={line.de} en={line.en} onWord={onWord} /></li>
          );
        })}</ol>
      </div>
      {questions.map((question, qi) => (
        <div key={qi} className="question">
          <Sentences text={question.de ?? question.q ?? ""} en={question.en} enClassName="opt__en"
                     translation={question.translation} lines={question.lines} onWord={onWord} />
          <Choices options={question.options} optionsEn={question.options_en}
                   picked={picked[qi]} answer={question.answer}
                   onPick={(option) => setPicked((p) => ({ ...p, [qi]: option }))} />
        </div>
      ))}
    </Head>
  );
}

function Passage({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const questions = (body.questions as (Shown & { options?: unknown; options_en?: unknown; answer?: string })[] | undefined) ?? [];
  const [picked, setPicked] = useState<Record<number, string>>({});
  return (
    <Head instructionDe={task.instruction_de ?? "Lesen Sie den Text."}
          instructionEn={task.instruction_en ?? copy.modules.reading} day={day}>
      <Sentences text={String(body.text ?? "")} en={body.en} translation={body.translation}
                 lines={body.lines} onWord={onWord} />
      {questions.map((question, qi) => (
        <div key={qi} className="question">
          <Sentences text={question.de ?? question.q ?? ""} en={question.en} enClassName="opt__en"
                     translation={question.translation} lines={question.lines} onWord={onWord} />
          <Choices options={question.options} optionsEn={question.options_en}
                   picked={picked[qi]} answer={question.answer}
                   onPick={(option) => setPicked((p) => ({ ...p, [qi]: option }))} />
        </div>
      ))}
    </Head>
  );
}

type Shown = {
  de?: string;
  text?: string;
  q?: string;
  en?: string;
  translation?: string;
  lines?: { de?: string; en?: string; translation?: string }[];
};
