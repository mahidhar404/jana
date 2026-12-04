/**
 * The API surface, typed.
 *
 * Fifteen exercise shapes differ from one another by a single key, and the old
 * JavaScript client had no way to say so — `api.grammar` was even defined twice,
 * the second definition silently shadowing the first for the whole life of the
 * file. Discriminated unions turn "which field does Teil 4 carry?" from a
 * runtime surprise into a compile error.
 */

// ---------------------------------------------------------------- primitives

/** Grammatical gender. Drives colour everywhere a noun is shown. */
export type Gender = "der" | "die" | "das";

/** FSRS grade. The numbers are the protocol and are recorded in the event log. */
export const Grade = { Again: 1, Hard: 2, Good: 3, Easy: 4 } as const;
export type Grade = (typeof Grade)[keyof typeof Grade];

export type Modul = "lesen" | "hoeren" | "schreiben" | "sprechen";
export type GrammarShape = "cloze" | "transform" | "choose" | "order";

/** Where a German string came from. Shown to the learner: unvalidated German
 *  must never look identical to validated German. */
export type Provenance = "remote" | "local" | "template" | "corpus";

// ------------------------------------------------------------------- session

export interface Stats {
  items: number;
  tracked: number;
  due: number;
  attempts: number;
  sessions: number;
  exam_date: string;
  predicted_items_on_exam_day: number;
  strong_on_exam_day: number;
}

export interface AppState {
  session_id: string | null;
  question: unknown | null;
  progress: unknown | null;
  done: boolean;
  stats: Stats;
}

/** The two models: DeepSeek serves every call; Gemma (on this Mac) is the fallback. */
export interface ModelHealth {
  up: boolean;
  model: string;
}

export interface Health {
  deepseek: ModelHealth;
  gemma: ModelHealth;
}

// --------------------------------------------------------------------- story

export interface SpeakOption {
  de: string;
  en: string;
  /** The day's target this line was built to make him say. Empty for a scripted beat. */
  target: string;
}

/** German with the English a beginner needs under it. */
export interface BilingualLine {
  de: string;
  en: string;
}

export interface StoryTurn {
  speaker: "npc" | "learner";
  de: string;
  en: string;
  correction: string;
  learner_input: string;
  input_lang: string;
  ord: number;
  provenance: Provenance;
  validated: boolean;
  new_words: string[];
}

export interface Story {
  day_number: number;
  title: string;
  setting: string;
  npc: string;
  theme: string;
  status: "open" | "complete";
  turns: StoryTurn[];
  turns_used: number;
  turns_target: number;
  complete: boolean;
  /** From the story plan; empty before the day has been written. */
  title_en: string;
  mission: string;
  side_missions: { title_en: string; task_en: string }[];
  /** How the day ends. Sent only once the day is complete. */
  cliffhanger: string;
  /** Lines that walk the scene and use today's words. */
  options?: SpeakOption[];
  /** The day's words with their English, from the story plan. */
  targets?: BilingualLine[];
}

export interface SpeakResult {
  turn: StoryTurn;
  day_number: number;
  turns_used: number;
  turns_target: number;
  complete?: boolean;
  correction?: string;
  options?: SpeakOption[];
}

// ---------------------------------------------------------------- vocabulary

export interface Word {
  lemma: string;
  en: string | null;
  gender: Gender | null;
  pos: string | null;
  note: string | null;
  parts?: string | null;
  plural?: string | null;
  principal_parts?: string | null;
  cefr_level?: string | null;
  cefr?: string | null;
  found?: boolean;
  word?: string;
}

export interface Flashcard {
  item_id: number;
  lemma: string;
  en: string | null;
  gender: Gender | null;
  glyph: string | null;
  context_de: string | null;
  context_en: string | null;
  rung: number;
  stability_days: number | null;
}

// ------------------------------------------------------------------- grammar

export interface GrammarPoint {
  id: number;
  name: string;
  level: string;
  description: string;
  rank: number;
  requires: string | null;
  lesson: { section: string; course: string } | null;
  reps: number;
  lapses: number;
  stability_days: number;
  due_at: string | null;
  locked: boolean;
  started: boolean;
}

/** The four drill shapes, as the browser receives them: without the answer or the
 *  explanation, which arrive in the `GrammarResult` once the learner has answered.
 *  `test_typed_answers.py` holds this. */
export interface ClozeBody { sentence: string; en?: string; translation?: string }
export interface TransformBody {
  sentence: string; en?: string; translation?: string;
  instruction_de: string; instruction_en: string;
}
/** No English per option: it would be identical lines or say which one is wrong. */
export interface ChooseBody { sentence?: string; en?: string; options: string[] }
/** `en` only when the model wrote a translation; a gloss would lay out the answer. */
export interface OrderBody { words: string[]; en?: string; translation?: string }

export interface GrammarTask {
  point: GrammarPoint;
  exercise_id: number;
  body: Partial<{
    cloze: ClozeBody;
    transform: TransformBody;
    choose: ChooseBody;
    order: OrderBody;
  }>;
}

export interface GrammarResult {
  correct: boolean;
  expected: string;
  note: string;
  why: string;
  due_at?: string;
  stability_days?: number;
}

// --------------------------------------------------------------------- audio

export interface Clip {
  clip_id: number;
  text: string;
  path: string;
  url?: string;
  source: string;
  seconds: number;
  score?: number;
}

/** `/api/hoeren/real`: a real recording to write down. The transcript is held back. */
export interface RealDictation {
  modul: "hoeren";
  instruction_de: string;
  instruction_en: string;
  body: { url: string; clip_id: number; seconds: number; origin: string; is_exam_audio: boolean };
}

export interface DictationResult {
  accuracy: number;
  correct: boolean;
  missed: string[];
  expected: string;
  /** English of the transcript. Gloss when the clip has no stored translation. */
  expected_en?: string;
}

export interface AudioStats {
  clips: number;
  minutes: number;
  ready: { ffmpeg: boolean; whisper: boolean; model: boolean };
  by_source: { source: string; clips: number }[];
}

// ------------------------------------------------------------- exam exercises

/**
 * One discriminated union per module. The `teil` field is the discriminant, so
 * narrowing on it gives the right body without a cast.
 */
export interface LesenTeil1 { teil: 1; text: string; statements: { de: string; en?: string }[] }
export interface LesenTeil2 { teil: 2; texts: string[]; questions: { de: string; options: string[] }[] }
export interface LesenTeil3 {
  teil: 3;
  ads: { key: string; de: string }[];
  situations: { de: string; en?: string }[];
}
export interface LesenTeil4 { teil: 4; topic: string; opinions: { who: string; de: string }[] }
export interface LesenTeil5 { teil: 5; rules: string[]; questions: { de: string; options: string[] }[] }
export type Lesen = LesenTeil1 | LesenTeil2 | LesenTeil3 | LesenTeil4 | LesenTeil5;

export interface HoerenTeil1 { teil: 1; clips: { de: string; question: string }[] }
export interface HoerenTeil2 { teil: 2; monologue: string; questions: { de: string; options: string[] }[] }
export interface HoerenTeil3 { teil: 3; dialogue: { who: string; de: string }[]; statements: { de: string }[] }
export interface HoerenTeil4 { teil: 4; speakers: string[]; statements: { de: string }[] }
export type Hoeren = HoerenTeil1 | HoerenTeil2 | HoerenTeil3 | HoerenTeil4;

export interface SchreibenTask {
  teil: 1 | 2 | 3;
  instruction_de: string;
  instruction_en: string;
  points: string[];
  words: number;
  register: "du" | "Sie" | "neutral";
  minutes: number;
}

export interface SchreibenScore {
  total: number;
  erfuellung: number;
  kohaerenz: number;
  wortschatz: number;
  strukturen: number;
  fixes: { was: string; now: string; why?: string; was_en?: string; now_en?: string }[];
  covered: boolean[];
  better_version?: string;
  better_version_en?: string;
}

export interface SprechenTask {
  teil: 1 | 2 | 3;
  instruction_de: string;
  instruction_en: string;
  prompt: string;
  minutes: number;
  partner?: { who: string; de: string };
}

/** Generic envelope the Teil endpoint returns. */
export interface TeilEnvelope<T> {
  modul: Modul;
  teil: number;
  body: T;
  exercise_id: number | null;
  anchor?: string;
  instruction_en?: string;
  instruction_de?: string;
}

// ------------------------------------------------------------------- journey

/** A single day on the journey map. Derived server-side from the arc + log. */
export interface JourneyDay {
  day: number;
  title: string;
  title_en: string;
  /** Today's mission; empty for a locked day, so the future is not spoiled. */
  mission: string;
  /** What happened; only for a finished day. */
  summary: string;
  /** Whether the story workshop has written this day yet. */
  written: boolean;
  setting: string;
  npc: string;
  theme: string;
  state: "done" | "today" | "locked";
  checkpoint: boolean;
  turns_used: number;
  turns_target: number;
  new_words: number;
}

export interface Act {
  id: number;
  name: string;
  place: string;
  from_day: number;
  to_day: number;
}

export interface Journey {
  today: number;
  total_days: number;
  acts: Act[];
  days: JourneyDay[];
  words_to_b1: number;
  due_today: number;
}

export type ActivityKind =
  | "episode" | "vocabulary" | "listening" | "reading" | "writing"
  | "speaking" | "grammar" | "due" | "checkpoint";

export interface Activity {
  kind: ActivityKind;
  hero: boolean;
  minutes: number;
  turns?: number;
  count?: number;
  who?: string;
  cta?: "start" | "resume" | "replay";
  real_recording?: boolean;
  at_risk?: number;
}

export interface DayDetail {
  day: JourneyDay;
  act: Act;
  new_words: { lemma: string; en: string | null; gender: Gender | null }[];
  due_today: number;
  due_at_risk: number;
  activities: Activity[];
}

export interface CodexWord extends Word {
  first_day: number | null;
  stability_days: number | null;
  seen: boolean;
}

export interface CodexPerson {
  id: string;
  name: string;
  role: string;
  /** Who they are; empty until they are met. */
  about: string;
  first_day: number;
  unlocked: boolean;
}

export interface CodexPlace {
  id: string;
  name: string;
  about: string;
  first_day: number;
  unlocked: boolean;
}

/** One of the sixty story days: who is there and where, when written. */
export interface CodexDay {
  day: number;
  written: boolean;
  title?: string;
  place: string;
  people: string[];
}

export interface Codex {
  words: CodexWord[];
  grammar: GrammarPoint[];
  people: CodexPerson[];
  places: CodexPlace[];
  /** All sixty days: place + people for each written day. */
  days: CodexDay[];
  collected_words: number;
  total_words: number;
}

/** `/api/grammar`: a sentence's grammar, explained. `error` when no model answered. */
export interface GrammarExplanation {
  summary: string;
  points: { part: string; rule: string; why: string }[];
  word_order: string;
  provenance?: string;
  error?: string;
}

/** `/api/literal`: one word of a sentence with its dictionary entry. */
export interface LiteralWord {
  surface: string;
  lemma: string;
  gloss: string;
  pos: string;
  gender: string | null;
  plural: string | null;
  principal_parts: string | null;
  note: string | null;
  found: boolean;
}
