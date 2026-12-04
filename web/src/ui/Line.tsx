import { useEffect, useState } from "react";
import { glossOf, subscribe, wantGloss } from "@/lib/glossary";
import { GermanText } from "./GermanText";

const TOKEN = /[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*/g;

/**
 * German with the English directly under it.
 *
 * A stored translation wins. Otherwise the line is the glossary, word by
 * word, and a word with no gloss is left out rather than guessed.
 */
export function Line({
  text, en, onWord, className = "", deClassName = "", enClassName = "line__en",
}: {
  text: string | null | undefined;
  en?: string | null;
  onWord?: (word: string) => void;
  className?: string;
  deClassName?: string;
  enClassName?: string;
}) {
  const glossed = useGlossLine(text ?? "");
  const stored = en?.trim() && en.trim() !== (text ?? "").trim() ? en.trim() : "";
  const english = stored || glossed;
  if (!text) return null;
  const german = <GermanText text={text} onWord={onWord} className={deClassName} />;
  const meaning = english ? <p className={enClassName}>{english}</p> : null;
  if (!className) return <>{german}{meaning}</>;
  return (
    <div className={`line ${className}`}>
      {german}
      {meaning}
    </div>
  );
}

function useGlossLine(text: string): string {
  const [line, setLine] = useState(() => glossLine(text));
  useEffect(() => {
    for (const word of text.match(TOKEN) ?? []) wantGloss(word);
    setLine(glossLine(text));
    return subscribe(() => setLine(glossLine(text)));
  }, [text]);
  return line;
}

function glossLine(text: string): string {
  const words = text.match(TOKEN) ?? [];
  const glosses = words.map((word) => glossOf(word)).filter((gloss): gloss is string => Boolean(gloss));
  return glosses.join(" ");
}
