import { useEffect, useRef, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { say, speak } from "@/lib/speech";
import { GermanText } from "@/ui/GermanText";
import { Loading } from "@/ui/Loading";
import { bodyOf, Head, VoiceBadge, useTeil } from "./shared";

export function Listening({ day }: { day?: number }) {
  const setTapped = useApp((s) => s.setTapped);
  const [teil, setTeil] = useState(0);
  const task = useTeil<Record<string, unknown>>("hoeren", Math.max(teil, 1), day);
  return (
    <>
      <div className="teiltabs">
        <button type="button" className={`teiltab teiltab--real ${teil === 0 ? "is-active" : ""}`}
                onClick={() => setTeil(0)}>{copy.activities.realRecording}</button>
        {[1, 2, 3, 4].map((n) => (
          <button key={n} type="button"
                  className={`teiltab ${teil === n ? "is-active" : ""}`}
                  onClick={() => setTeil(n)}>{copy.modules.part(n)}</button>
        ))}
      </div>
      {teil === 0 ? <RealAudio onWord={setTapped} />
        : !task ? <Loading />
        : teil === 2 ? <SingleListen task={task} day={day} onWord={setTapped} />
        : teil === 4 ? <WhoSaidIt task={task} day={day} onWord={setTapped} />
        : <Dictation task={task} day={day} onWord={setTapped} />}
    </>
  );
}

function RealAudio({ onWord }: { onWord: (w: string) => void }) {
  const [clip, setClip] = useState<Record<string, unknown> | null>(null);
  const [typed, setTyped] = useState("");
  const [result, setResult] = useState<{ accuracy: number; missed: string[] } | null>(null);
  const player = useRef<HTMLAudioElement>(null);

  const load = () => {
    setClip(null); setTyped(""); setResult(null);
    api.hoerenReal().then((t) => setClip(t as unknown as Record<string, unknown>))
      .catch(() => setClip({ error: true }));
  };
  useEffect(load, []);

  if (!clip) return <Loading />;
  if (clip.error) {
    return (
      <div className="panel">
        <h2>{copy.status.failed}</h2>
        <p className="sub">No recordings indexed yet.</p>
      </div>
    );
  }
  const body = (clip.body ?? clip) as Record<string, unknown>;
  const url = String(body.url ?? "");
  const text = String(body.text ?? "");
  const check = () => {
    const said = typed.toLowerCase().replace(/[^\wäöüß\s]/g, " ").split(/\s+/).filter(Boolean);
    const want = text.toLowerCase().replace(/[^\wäöüß\s]/g, " ").split(/\s+/).filter(Boolean);
    const hit = want.filter((w) => said.includes(w));
    setResult({ accuracy: want.length ? hit.length / want.length : 0,
                missed: want.filter((w) => !said.includes(w)) });
  };

  return (
    <div className="panel">
      <p className={`anchor ${body.is_exam_audio ? "anchor--exam" : ""}`}>
        {body.is_exam_audio ? copy.provenance.corpus : String(body.origin ?? "")}
      </p>
      <p className="sub">{copy.exam.instructions}</p>
      <div className="listen">
        <button type="button" className="playbig" onClick={() => {
          if (player.current) { player.current.currentTime = 0; void player.current.play(); }
        }}>▶</button>
        <button type="button" className="btn btn--ghost" onClick={() => {
          if (player.current) {
            player.current.playbackRate = 0.65;
            player.current.currentTime = 0;
            void player.current.play();
          }
        }}>0.5×</button>
        <span className="muted">{String(body.seconds ?? "")}s</span>
        <VoiceBadge source="recording" />
        <audio ref={player} src={url} preload="auto" />
      </div>
      <input className="field" value={typed} placeholder={copy.episode.placeholder}
             onChange={(e) => setTyped(e.target.value)}
             onKeyDown={(e) => { if (e.key === "Enter") result ? load() : check(); }} />
      <div className="row">
        <button type="button" className="btn" onClick={result ? load : check}>
          {result ? copy.exam.continue : copy.exam.check}
        </button>
      </div>
      {result ? (
        <div style={{ marginTop: 16 }}>
          <p className={result.accuracy >= 0.8 ? "ok" : "warn"}>
            {(result.accuracy * 100).toFixed(0)}%
            {result.missed.length ? ` · ${result.missed.join(", ")}` : ""}
          </p>
          <GermanText text={text} onWord={onWord} />
        </div>
      ) : null}
    </div>
  );
}

function SingleListen({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const text = String(body.monologue ?? body.text ?? "");
  const statements = (body.statements as { de?: string; text?: string; true?: boolean }[] | undefined) ?? [];
  const [played, setPlayed] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [via, setVia] = useState<string | null>(null);
  const [picked, setPicked] = useState<Record<number, boolean>>({});
  const [revealed, setRevealed] = useState(false);
  const score = statements.filter((s, i) => picked[i] === s.true).length;

  const play = async () => {
    setPlayed(true); setPlaying(true);
    const outcome = await say(text, { rate: 0.92 });
    setVia(outcome.source);
    setPlaying(false);
  };

  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <div className="listen">
        <button type="button" className={`playbig ${playing ? "is-playing" : ""}`}
                disabled={played} onClick={() => void play()}>
          {playing ? <span className="bars"><i /><i /><i /><i /></span> : "▶"}
        </button>
        <p className="muted">
          {played ? copy.exam.playOnce : copy.exam.playOnce}
          {via ? <VoiceBadge source={via} /> : null}
        </p>
      </div>
      {statements.map((statement, index) => (
        <div key={index} className={`statement ${revealed
          ? (picked[index] === statement.true ? "is-right" : "is-wrong") : ""}`}>
          <GermanText text={statement.de ?? statement.text ?? ""} onWord={onWord} />
          <div className="keys">
            {[true, false].map((value) => (
              <button key={String(value)} type="button" disabled={revealed}
                      className={`key key--wide ${picked[index] === value ? "is-on" : ""} ${
                        revealed && value === statement.true ? "is-answer" : ""}`}
                      onClick={() => setPicked((p) => ({ ...p, [index]: value }))}>
                {value ? copy.exam.correct : copy.exam.wrong}
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="row">
        {!revealed ? (
          <button type="button" className="btn"
                  disabled={Object.keys(picked).length < statements.length}
                  onClick={() => setRevealed(true)}>{copy.exam.check}</button>
        ) : (
          <span className={score === statements.length ? "ok" : "warn"}>
            {score} / {statements.length}
          </span>
        )}
      </div>
    </Head>
  );
}

function WhoSaidIt({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const turns = (body.dialogue as { who?: string; speaker?: string; de?: string; text?: string }[] | undefined)
    ?? (body.turns as { who?: string; speaker?: string; de?: string; text?: string }[] | undefined)
    ?? [];
  const statements = (body.statements as { de?: string; text?: string; who?: string }[] | undefined) ?? [];
  const speakers = (body.speakers as string[] | undefined) ?? ["A", "B"];
  const [picked, setPicked] = useState<Record<number, string>>({});
  const [revealed, setRevealed] = useState(false);
  const [plays, setPlays] = useState(0);
  const [playing, setPlaying] = useState(false);
  const score = statements.filter((s, i) => picked[i] === s.who).length;
  const playsLeft = Math.max(0, 2 - plays);

  const playAll = async () => {
    if (plays >= 2 || playing) return;
    setPlays((n) => n + 1);
    setPlaying(true);
    for (const turn of turns) {
      await speak(turn.de ?? turn.text ?? "", { rate: 0.92 });
    }
    setPlaying(false);
  };

  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <div className="listen">
        <button type="button" className={`playbig ${playing ? "is-playing" : ""}`}
                disabled={plays >= 2 || playing} onClick={() => void playAll()}>
          {playing ? <span className="bars"><i /><i /><i /><i /></span> : "▶"}
        </button>
        <p className="muted">{copy.exam.playsLeft(playsLeft)}</p>
      </div>
      {revealed ? (
        <div className="dialogue">
          {turns.map((turn, i) => (
            <div key={i} className="dline">
              <span className="dline__who">{turn.who ?? turn.speaker}</span>
              <GermanText text={turn.de ?? turn.text ?? ""} onWord={onWord} />
            </div>
          ))}
        </div>
      ) : null}
      {statements.map((statement, index) => (
        <div key={index} className={`statement ${revealed
          ? (picked[index] === statement.who ? "is-right" : "is-wrong") : ""}`}>
          <GermanText text={statement.de ?? statement.text ?? ""} onWord={onWord} />
          <div className="keys">
            {[...speakers, "beide"].map((value) => (
              <button key={value} type="button" disabled={revealed}
                      className={`key key--wide ${picked[index] === value ? "is-on" : ""} ${
                        revealed && value === statement.who ? "is-answer" : ""}`}
                      onClick={() => setPicked((p) => ({ ...p, [index]: value }))}>
                {value}
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="row">
        {!revealed ? (
          <button type="button" className="btn"
                  disabled={Object.keys(picked).length < statements.length}
                  onClick={() => setRevealed(true)}>{copy.exam.check}</button>
        ) : <span className={score === statements.length ? "ok" : "warn"}>
              {score} / {statements.length}</span>}
      </div>
    </Head>
  );
}

function Dictation({ task, day, onWord }: {
  task: { body?: unknown; instruction_de?: string; instruction_en?: string };
  day?: number; onWord: (w: string) => void;
}) {
  const body = bodyOf(task);
  const text = String(body.text ?? "");
  const [heard, setHeard] = useState("");
  const [result, setResult] = useState<{ correct?: boolean; accuracy?: number; missed?: string[] } | null>(null);
  const [via, setVia] = useState<string | null>(null);
  const [plays, setPlays] = useState(0);
  const playsLeft = Math.max(0, 2 - plays);

  const play = async (rate: number) => {
    if (plays >= 2) return;
    setPlays((n) => n + 1);
    const outcome = await say(text, { rate });
    setVia(outcome.source);
  };

  const check = async () => {
    setResult(await api.hoerenAnswer({
      response: heard, reference: text, item_ids: (body.item_ids as number[] | undefined) ?? [], teil: 3,
    }) as { correct?: boolean; accuracy?: number; missed?: string[] });
  };

  return (
    <Head instructionDe={task.instruction_de} instructionEn={task.instruction_en} day={day}>
      <div className="listen">
        <button type="button" className="playbig" disabled={plays >= 2}
                onClick={() => void play(0.85)}>▶</button>
        {result ? (
          <button type="button" className="btn btn--ghost"
                  onClick={() => void speak(text, { rate: 0.5 })}>0.5×</button>
        ) : (
          <p className="muted">{copy.exam.playsLeft(playsLeft)}</p>
        )}
        {via ? <VoiceBadge source={via} /> : null}
      </div>
      <input className="field" value={heard} placeholder={copy.episode.placeholder}
             onChange={(e) => setHeard(e.target.value)}
             onKeyDown={(e) => { if (e.key === "Enter") void check(); }} />
      <div className="row">
        <button type="button" className="btn" onClick={() => void check()}>{copy.exam.check}</button>
      </div>
      {result ? (
        <div style={{ marginTop: 14 }}>
          <p className={result.correct || (result.accuracy ?? 0) >= 0.8 ? "ok" : "warn"}>
            {result.accuracy != null ? `${(result.accuracy * 100).toFixed(0)}%` : (result.correct ? copy.exam.correct : copy.exam.wrong)}
          </p>
          <GermanText text={text} onWord={onWord} />
        </div>
      ) : null}
    </Head>
  );
}
