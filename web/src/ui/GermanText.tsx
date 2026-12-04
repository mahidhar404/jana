import { useEffect, useState } from "react";
import { glossOf, subscribe, wantGloss } from "@/lib/glossary";

const TOKEN = /([A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*)/g;

/**
 * German with every word hoverable and clickable. Punctuation stays inert.
 * Hover shows the English gloss from the preloaded dictionary; click still
 * opens the full word card.
 */
export function GermanText({
  text, onWord, className = "", as: Tag = "p", inherit = false,
}: {
  text: string | null | undefined;
  onWord?: (word: string) => void;
  className?: string;
  as?: "p" | "span" | "h1" | "h2";
  inherit?: boolean;
}) {
  if (!text) return null;
  const parts = String(text).split(TOKEN);
  return (
    <Tag lang="de" className={`de ${inherit ? "de--inherit" : ""} ${className}`}>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <Tok key={index} word={part} onWord={onWord} />
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </Tag>
  );
}

function Tok({ word, onWord }: { word: string; onWord?: (w: string) => void }) {
  const en = useGloss(word);
  return (
    <span
      className="tok"
      role="button"
      tabIndex={0}
      onClick={(event) => { event.stopPropagation(); onWord?.(word); }}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          event.stopPropagation();
          onWord?.(word);
        }
      }}
    >
      {word}
      {en ? <span className="tok__tip" role="tooltip">{en}</span> : null}
    </span>
  );
}

function useGloss(word: string): string | undefined {
  const [en, setEn] = useState(() => glossOf(word));
  useEffect(() => {
    wantGloss(word);
    setEn(glossOf(word));
    return subscribe(() => setEn(glossOf(word)));
  }, [word]);
  return en;
}
