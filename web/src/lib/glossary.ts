/**
 * Local German → English, loaded once from the syllabus and function-word
 * table. Hover reads this map. Inflected forms that are not stored as their
 * own surfaces are filled by a batched lookup the first time they appear.
 *
 * No model. An unknown word stays unknown rather than inventing a gloss.
 */

import { api } from "./api";

type Listener = () => void;

const glosses = new Map<string, string>();
const pending = new Set<string>();
const listeners = new Set<Listener>();
const queue = new Set<string>();

let loaded = false;
let timer = 0;

/** Match Python str.casefold for ß and capitals. */
export function glossKey(word: string): string {
  return word
    .replace(/[.,!?;:„“"»«()]/g, "")
    .replace(/ß/g, "ss")
    .toLowerCase();
}

export function glossOf(word: string): string | undefined {
  const key = glossKey(word);
  if (!key) return undefined;
  return glosses.get(key);
}

export function subscribe(listener: Listener): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

function notify(): void {
  for (const listener of listeners) listener();
}

function remember(word: string, en: string): void {
  const key = glossKey(word);
  if (!key || !en) return;
  glosses.set(key, en);
}

export async function loadGlossary(): Promise<void> {
  if (loaded) return;
  loaded = true;
  try {
    const { glosses: table } = await api.glossary();
    for (const [word, en] of Object.entries(table)) remember(word, en);
    notify();
  } catch {
    loaded = false;
  }
}

export function wantGloss(word: string): void {
  const key = glossKey(word);
  if (!key || glosses.has(key) || pending.has(key)) return;
  pending.add(key);
  queue.add(word);
  window.clearTimeout(timer);
  timer = window.setTimeout(() => { void flush(); }, 40);
}

async function flush(): Promise<void> {
  const words = [...queue];
  queue.clear();
  if (!words.length) return;
  try {
    const { glosses: table } = await api.lookupBatch(words);
    for (const [word, en] of Object.entries(table)) remember(word, en);
    notify();
  } catch {
    for (const word of words) pending.delete(glossKey(word));
  }
}
