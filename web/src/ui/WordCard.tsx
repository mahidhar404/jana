import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { speak } from "@/lib/speech";
import type { Word } from "@/lib/types";

/**
 * Opens when a German word is clicked. Shows the lemma, not the surface form:
 * click `fährst` and you get `fahren`. Resolution is server-side.
 */
export function WordCard({ word, onClose }: { word: string; onClose: () => void }) {
  const [entry, setEntry] = useState<Word | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    setEntry(null);
    setFailed(false);
    api.lookup(word)
      .then((data) => live && setEntry(data))
      .catch(() => live && setFailed(true));
    return () => { live = false; };
  }, [word]);

  const lemma = entry?.lemma ?? word;
  return (
    <aside className="wordcard" onClick={(e) => e.stopPropagation()}>
      <header>
        <div>
          <span className="wordcard__lemma">{lemma}</span>
          {entry?.gender ? (
            <span className={`gender gender--${entry.gender}`}>{entry.gender}</span>
          ) : null}
          {entry?.pos ? <span className="wordcard__pos">{entry.pos}</span> : null}
        </div>
        <button type="button" className="wordcard__close" onClick={onClose}
                aria-label={copy.word.close}>✕</button>
      </header>

      {!entry && !failed ? <p className="muted">{copy.status.loading}</p> : null}
      {failed ? <p className="muted">{copy.word.noGloss}</p> : null}

      {entry ? (
        <>
          <p className="wordcard__en">{entry.en || copy.word.noGloss}</p>
          {entry.note ? <p className="wordcard__note">{entry.note}</p> : null}
          {entry.plural ? (
            <p className="wordcard__parts">{copy.word.plural}: <b>die {entry.plural}</b></p>
          ) : null}
          {entry.principal_parts ? (
            <p className="wordcard__parts">{copy.word.partsOf}: <b>{entry.principal_parts}</b></p>
          ) : null}
          {entry.cefr || entry.cefr_level ? (
            <span className="chip">{entry.cefr ?? entry.cefr_level}</span>
          ) : null}
          <div className="row">
            <button type="button" className="btn btn--ghost"
                    onClick={() => void speak(lemma, { rate: 0.85 })}>
              {copy.codex.tapToHear}
            </button>
            <button type="button" className="btn btn--ghost"
                    onClick={() => void speak(lemma, { rate: 0.5 })}>
              0.5×
            </button>
          </div>
        </>
      ) : null}
    </aside>
  );
}
