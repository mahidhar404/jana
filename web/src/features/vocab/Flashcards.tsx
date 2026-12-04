import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { genderClass, glyphFor } from "@/lib/glyphs";
import { speak } from "@/lib/speech";
import { Grade, type Flashcard, type Gender } from "@/lib/types";
import { GermanText } from "@/ui/GermanText";
import { LoadFailed } from "@/ui/LoadFailed";
import { Loading } from "@/ui/Loading";

const GRADES = [
  { grade: Grade.Again, label: copy.vocab.again, hint: copy.vocab.againHint, tone: "bad" },
  { grade: Grade.Hard,  label: copy.vocab.hard,  hint: copy.vocab.hardHint,  tone: "warm" },
  { grade: Grade.Good,  label: copy.vocab.good,  hint: copy.vocab.goodHint,  tone: "ok" },
  { grade: Grade.Easy,  label: copy.vocab.easy,  hint: copy.vocab.easyHint,  tone: "easy" },
] as const;

/**
 * German-first, self-graded. Multiple choice measures recognition; FSRS
 * wants to know how hard the retrieval was, and only the learner knows that.
 */
export function Flashcards({ day }: { day?: number }) {
  const setTapped = useApp((s) => s.setTapped);
  const [cards, setCards] = useState<Flashcard[] | null>(null);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [article, setArticle] = useState<Gender | null>(null);
  const [done, setDone] = useState(0);
  const [gradeError, setGradeError] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const saving = useRef(false);

  const load = useCallback(() => {
    setLoadError(false);
    api.flashcards(day, 20).then((list) => {
      setCards(list); setIndex(0); setFlipped(false); setArticle(null); setDone(0);
      setGradeError(false);
    }).catch(() => { setCards([]); setLoadError(true); });
  }, [day]);

  useEffect(load, [load]);

  const card = cards?.[index];
  const needsArticle = Boolean(card?.gender);
  const canFlip = !needsArticle || article != null;

  const grade = useCallback(async (value: Grade) => {
    if (!card || saving.current) return;
    saving.current = true;
    setGradeError(false);
    try {
      await api.grade(card.item_id, value);
    } catch {
      setGradeError(true);
      saving.current = false;
      return;
    }
    saving.current = false;
    setDone((n) => n + 1);
    setFlipped(false);
    setArticle(null);
    setIndex((i) => i + 1);
  }, [card]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLInputElement) return;
      if (!flipped && canFlip && (event.key === " " || event.key === "Enter")) {
        event.preventDefault(); setFlipped(true); return;
      }
      if (flipped && ["1", "2", "3", "4"].includes(event.key)) {
        grade(Number(event.key) as Grade);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [flipped, canFlip, grade]);

  if (!cards) return <Loading />;
  if (loadError) return <LoadFailed onRetry={load} />;
  if (!card) {
    return (
      <div className="panel center" style={{ minHeight: 260 }}>
        <h2>{copy.vocab.remaining(done, done)}</h2>
        <p className="sub">{copy.me.nothingDue}</p>
        <button type="button" className="btn" onClick={load}>{copy.status.retry}</button>
      </div>
    );
  }

  const glyph = glyphFor(card.lemma);

  return (
    <div className="deck">
      <div className="deck__meta">
        <span>{copy.vocab.remaining(index + 1, cards.length)}</span>
        {day ? <span className="anchor" style={{ margin: 0 }}>{copy.activities.fromDay(day)}</span> : null}
      </div>

      <div className={`card ${flipped ? "is-flipped" : ""} ${flipped ? genderClass(card.gender) : ""}`}
           onClick={() => canFlip && !flipped && setFlipped(true)}
           onKeyDown={(e) => { if (e.key === "Enter" && canFlip) setFlipped(true); }}
           role="button" tabIndex={0}>
        <div className="card__face card__front">
          <div className="card__word" lang="de">{card.lemma}</div>
          <button type="button" className="card__speak"
                  onClick={(e) => { e.stopPropagation(); void speak(card.lemma, { rate: 0.8 }); }}>
            ▶
          </button>
          {needsArticle && !article ? (
            <p className="card__tap">{copy.vocab.whichArticle}</p>
          ) : (
            <p className="card__tap">{copy.vocab.flip}</p>
          )}
        </div>
        <div className="card__face card__back">
          {glyph ? <div className="card__glyph">{glyph}</div> : null}
          <div className="card__word" lang="de">
            {card.gender ? <span className="card__art">{card.gender}</span> : null}
            {card.lemma}
          </div>
          {card.gender ? (
            <p className={article === card.gender ? "ok" : "warn"} style={{ margin: "0 0 12px" }}>
              {article === card.gender ? copy.exam.correct : copy.vocab.articleWas(card.gender)}
            </p>
          ) : null}
          <p className="card__en">{card.en}</p>
          {card.context_de ? (
            <div className="card__context">
              <span className="card__ctxlabel">{copy.vocab.inContext}</span>
              <GermanText text={card.context_de} onWord={setTapped} />
              <p className="card__ctxen">{card.context_en}</p>
            </div>
          ) : null}
        </div>
      </div>

      {gradeError ? (
        <p className="warn" role="alert">{copy.vocab.gradeFailed}</p>
      ) : null}
      {flipped ? (
        <div className="grades">
          {GRADES.map((g) => (
            <button key={g.grade} type="button" className={`grade grade--${g.tone}`}
                    onClick={() => void grade(g.grade)}>
              <b>{g.label}</b><span>{g.hint}</span><kbd>{g.grade}</kbd>
            </button>
          ))}
        </div>
      ) : needsArticle && !article ? (
        <div className="keys" style={{ justifyContent: "center" }}>
          {(["der", "die", "das"] as const).map((g) => (
            <button key={g} type="button" className={`key key--wide ${article === g ? "is-on" : ""}`}
                    onClick={() => setArticle(g)}>
              {g}
            </button>
          ))}
        </div>
      ) : (
        <p className="composer__hint">{copy.vocab.sayAloud}</p>
      )}
    </div>
  );
}
