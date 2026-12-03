/**
 * Typed client. One function per endpoint, no ambient state.
 *
 * The JavaScript version defined `grammar` twice — the curriculum call silently
 * shadowed the explain call for the life of the file, so `api.grammar(text)`
 * never reached `/api/grammar`. Duplicate keys are a compile error here, which
 * is most of the argument for this port.
 */

import type {
  AppState, AudioStats, Clip, Codex, DayDetail, DictationResult, Flashcard, GrammarPoint,
  GrammarExplanation, GrammarResult, GrammarShape, GrammarTask, Grade, Health, LiteralWord, Journey, Modul, SchreibenScore,
  RealDictation, SchreibenTask, SpeakResult, SprechenTask, Stats, Story, TeilEnvelope, Word,
} from "./types";

export class ApiError extends Error {
  constructor(readonly path: string, readonly status: number, readonly body: string) {
    super(`${path} → ${status}`);
    this.name = "ApiError";
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

function qs(params: Query): string {
  const pairs = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`);
  return pairs.length ? `?${pairs.join("&")}` : "";
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new ApiError(path, res.status, await res.text().catch(() => ""));
  return res.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown = {}): Promise<T> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new ApiError(path, res.status, await res.text().catch(() => ""));
  return res.json() as Promise<T>;
}

export const api = {
  // ---------------------------------------------------------------- session
  state: () => get<AppState>("/api/state"),
  stats: () => get<Stats>("/api/stats"),
  health: () => get<Health>("/api/health"),

  // ------------------------------------------------------------------ story
  // The exchange is deliberately two calls. Doing both model calls before
  // responding meant the learner spoke, the scene sat silent for four seconds,
  // then played both lines at once. Do not merge them.
  story: (day?: number) => get<Story>(`/api/story${qs({ day })}`),
  speak: (text: string, day?: number) =>
    post<SpeakResult>("/api/story/say", { text, day }),
  reply: (day?: number) => post<SpeakResult>("/api/story/reply", { day }),
  dayVocabulary: async (day: number) => {
    const r = await get<{ words: Word[] }>(`/api/story/${day}/vocabulary`);
    return r.words;
  },

  // -------------------------------------------------------------- vocabulary
  flashcards: async (day?: number, limit = 20) => {
    const r = await get<{ cards: Flashcard[] }>(`/api/flashcards${qs({ day, limit })}`);
    return r.cards;
  },
  grade: (itemId: number, grade: Grade) =>
    post<{ due_at: string; stability_days: number }>("/api/grade", {
      item_id: itemId, grade,
    }),
  lookup: (word: string) => get<Word>(`/api/lookup${qs({ word })}`),
  glossary: () => get<{ glosses: Record<string, string> }>("/api/glossary"),
  lookupBatch: (words: string[]) =>
    post<{ glosses: Record<string, string> }>("/api/lookup/batch", { words }),
  literal: (text: string) => post<{ words: LiteralWord[] }>("/api/literal", { text }),
  /** Explain a German sentence's grammar. Distinct from `grammarCurriculum` —
   *  conflating these two is the bug this port fixes. */
  explainGrammar: (text: string) => post<GrammarExplanation>("/api/grammar", { text }),

  // ----------------------------------------------------------------- grammar
  grammarCurriculum: async (level?: string) => {
    const r = await get<{ points: GrammarPoint[] }>(
      `/api/grammar/curriculum${qs({ level })}`);
    return r.points;
  },
  grammarProgress: async () => {
    const r = await get<{ points: GrammarPoint[] }>("/api/grammar/progress");
    return r.points;
  },
  grammarNext: (day?: number) => get<GrammarTask>(`/api/grammar/next${qs({ day })}`),
  grammarPoint: (id: number, day?: number) =>
    get<GrammarTask>(`/api/grammar/point/${id}${qs({ day })}`),
  grammarAnswer: (payload: { exercise_id: number; shape: GrammarShape; response: string }) =>
    post<GrammarResult>("/api/grammar/answer", payload),

  // -------------------------------------------------------------------- exam
  teil: <T>(modul: Modul, teil: number, day?: number) =>
    get<TeilEnvelope<T>>(`/api/teil/${modul}/${teil}${qs({ day })}`),
  lesen: <T>(teil: number, day?: number) => get<T>(`/api/lesen${qs({ teil, day })}`),
  lesenAnswer: (payload: Record<string, unknown>) =>
    post<{ correct: boolean; expected: unknown }>("/api/lesen/answer", payload),
  hoeren: <T>(teil: number, day?: number) => get<T>(`/api/hoeren${qs({ teil, day })}`),
  hoerenAnswer: (payload: Record<string, unknown>) =>
    post<{ correct: boolean; expected: unknown }>("/api/hoeren/answer", payload),
  schreiben: (teil: number, day?: number) =>
    get<SchreibenTask>(`/api/schreiben${qs({ teil, day })}`),
  schreibenGrade: (payload: { teil: number; response: string; points?: string[] }) =>
    post<SchreibenScore>("/api/schreiben/grade", payload),
  sprechen: (teil: number, day?: number) =>
    get<SprechenTask>(`/api/sprechen${qs({ teil, day })}`),
  sprechenGrade: (payload: { teil: number; response: string; prompt?: string }) =>
    post<SchreibenScore>("/api/sprechen/grade", payload),

  // ------------------------------------------------------------------- audio
  /** A real recording of this exact sentence, or null. Never a similar one —
   *  the server threshold is 0.95 and falling back to synthesis is correct. */
  audioFor: async (text: string) => {
    const r = await get<{ clip: Clip | null }>(`/api/audio/for${qs({ text })}`);
    return r.clip;
  },
  audioStats: () => get<AudioStats>("/api/audio/stats"),
  hoerenReal: () => get<RealDictation>("/api/hoeren/real"),
  hoerenRealAnswer: (clip_id: number, response: string) =>
    post<DictationResult>("/api/hoeren/real/answer", { clip_id, response }),

  // ----------------------------------------------------------------- journey
  journey: () => get<Journey>("/api/journey"),
  day: (n: number) => get<DayDetail>(`/api/journey/day/${n}`),
  codex: () => get<Codex>("/api/codex"),
};

export type Api = typeof api;
