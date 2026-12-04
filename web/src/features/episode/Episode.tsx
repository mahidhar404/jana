import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { canListen, listen, say, stopSpeaking } from "@/lib/speech";
import type { SpeakResult, Story, StoryTurn } from "@/lib/types";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";
import { isUnchecked } from "./checked";
import { Episode3D } from "./Episode3D";
import { Transcript } from "./Transcript";

/**
 * The daily episode, performed on the 3D stage.
 *
 * One exchange is two requests. The learner's line appears and is spoken
 * while the other character's answer is still being generated; it is then
 * held behind a button so the two acts of attention stay separate.
 */
export function Episode({ day }: { day: number }) {
  const voice = useApp((s) => s.voice);
  const transcript = useApp((s) => s.transcript);
  const toggleTranscript = useApp((s) => s.toggleTranscript);
  const setTapped = useApp((s) => s.setTapped);
  const go = useApp((s) => s.go);

  const [story, setStory] = useState<Story | null>(null);
  const [active, setActive] = useState(-1);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [pending, setPending] = useState<SpeakResult | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const recog = useRef<ReturnType<typeof listen>>(null);

  const play = useCallback(async (turn: StoryTurn, index: number) => {
    setActive(index);
    if (voice && !isUnchecked(turn)) {
      await say(turn.de, { rate: 0.9, pitch: turn.speaker === "npc" ? 1.08 : 0.95 });
    }
    else await new Promise((r) => setTimeout(r, Math.min(4200, 900 + turn.de.length * 45)));
  }, [voice]);

  useEffect(() => {
    let live = true;
    api.story(day).then(async (data) => {
      if (!live) return;
      setStory(data);
      const last = data.turns.length - 1;
      if (last >= 0) await play(data.turns[last]!, last);
    }).catch(() => live && setFailed(true));
    return () => { live = false; stopSpeaking(); };
  }, [day, play, attempt]);

  const send = async (text?: string) => {
    const said = (text ?? draft).trim();
    if (!said || busy || pending || !story) return;
    setBusy(true);
    setFailed(false);
    try {
      const mine = await api.speak(said, day);
      // Clear only after the line is accepted. A failed send must keep the draft.
      setDraft("");
      setStory((prev) => prev && {
        ...prev,
        turns: [...prev.turns, mine.turn],
        turns_used: mine.turns_used,
        options: mine.options ?? prev.options,
      });
      const incoming = api.reply(day);
      await play(mine.turn, (story.turns.length));
      setPending(await incoming);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  };

  const advance = async () => {
    if (!pending || !story) return;
    const theirs = pending;
    setPending(null);
    setStory((prev) => prev && {
      ...prev,
      turns: [...prev.turns, theirs.turn],
      complete: theirs.complete ?? prev.complete,
      options: theirs.options ?? prev.options,
    });
    await play(theirs.turn, story.turns.length);
    // The day's ending arrives only once it is complete: fetch it, never guess it.
    if (theirs.complete) setStory(await api.story(day));
    inputRef.current?.focus();
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!pending) return;
      if (event.target instanceof HTMLInputElement && event.key !== "Enter") return;
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); void advance(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const toggleMic = () => {
    if (listening) { recog.current?.stop(); return; }
    recog.current = listen({
      onPartial: setDraft,
      onFinal: setDraft,
      onEnd: () => setListening(false),
      onError: () => setListening(false),
    });
    if (recog.current) setListening(true);
  };

  if (!story) {
    return failed
      ? <LoadFailed onRetry={() => { setFailed(false); setAttempt((n) => n + 1); }} />
      : <Loading />;
  }

  const progress = Math.min(100, (story.turns_used / story.turns_target) * 100);
  const awaiting = !busy && !pending;

  return (
    <div className="ep-page">
      <Episode3D
        story={story}
        activeTurn={active}
        awaitingInput={awaiting}
        showCue={false}
        docked
        onWord={setTapped}
      />

      {!transcript ? (
        <button type="button" className="scriptbtn"
                onClick={(e) => { e.stopPropagation(); toggleTranscript(); }}>
          {copy.episode.transcript} <b>{story.turns.length}</b>
        </button>
      ) : null}
      <Transcript turns={story.turns} npc={story.npc} title={story.title}
                  day={story.day_number} open={transcript}
                  onClose={toggleTranscript} onWord={setTapped} />

      <div className="composer" onClick={(e) => e.stopPropagation()}>
        {story.mission ? (
          <p className="composer__mission">
            <b>{copy.journey.mission}</b> {story.mission}
          </p>
        ) : null}
        {!story.complete && story.options?.length ? (
          <div className="composer__options" role="group" aria-label={copy.episode.choices}>
            {story.options.map((option) => (
              <button key={option.de} type="button" className="choice"
                      disabled={!awaiting}
                      onClick={() => void send(option.de)}>
                <span className="choice__de">{option.de}</span>
                {option.en ? <span className="choice__en">{option.en}</span> : null}
              </button>
            ))}
          </div>
        ) : null}
        <div className="composer__meta">
          <div className="composer__bar"><i style={{ width: `${progress}%` }} /></div>
          <span>{copy.episode.turnOf(story.turns_used, story.turns_target)}</span>
        </div>
        {(story.targets ?? []).length > 0 ? (
          <ul className="composer__targets" aria-label={copy.episode.targets}>
            {(story.targets ?? []).map((target) => (
              <li key={target.de}>
                <span className="opt__de">{target.de}</span>
                <span className="opt__en">{target.en}</span>
              </li>
            ))}
          </ul>
        ) : null}
        {story.complete ? (
          <div className="composer__row">
            <p className="composer__hint" style={{ flex: 1 }}>
              {story.cliffhanger || copy.episode.episodeComplete}
            </p>
            <button type="button" className="btn"
                    onClick={() => go({ name: "day", day })}>
              {copy.episode.continueToActivities}
            </button>
          </div>
        ) : (
          <>
            <div className="composer__row">
              {canListen() ? (
                <button type="button" className={`mic ${listening ? "is-live" : ""}`}
                        onClick={toggleMic} title={copy.episode.speak}>🎤</button>
              ) : null}
              <input
                ref={inputRef}
                value={draft}
                disabled={busy || Boolean(pending)}
                placeholder={busy ? copy.episode.thinking : copy.episode.placeholder}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") void send(); }}
              />
              {pending ? (
                <button type="button" className="btn btn--next" onClick={() => void advance()}>
                  {copy.episode.theirTurn}
                </button>
              ) : (
                <button type="button" className="btn"
                        disabled={busy || !draft.trim()}
                        onClick={() => void send()}>
                  {busy ? copy.episode.thinking : copy.episode.sayIt}
                </button>
              )}
            </div>
            <p className="composer__hint" role={failed ? "alert" : undefined}>
              {failed
                ? (draft.trim() ? copy.episode.sendFailed : copy.status.failed)
                : copy.episode.hint}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
