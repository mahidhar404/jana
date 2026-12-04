/**
 * Shared app state.
 *
 * Deliberately small. Server state is fetched, never mirrored — if a component
 * and the database disagree, the database is right. What lives here is only the
 * state that genuinely spans routes: which day is open, whether the transcript
 * is showing, whether voice is on, and the word the learner just tapped.
 */

import { create } from "zustand";
import type { ActivityKind, Story } from "@/lib/types";

export type { ActivityKind };

/** Which Codex list to open. Days is the story review; the others are the collection. */
export type CodexFocus = "days" | "people" | "places" | "words" | "grammar";

export type Route =
  | { name: "journey" }
  | { name: "day"; day: number }
  | { name: "episode"; day: number }
  | { name: "activity"; day: number; kind: ActivityKind }
  | { name: "codex"; focus?: CodexFocus; day?: number }
  | { name: "exam" }
  | { name: "me" };

interface AppStore {
  route: Route;
  go: (route: Route) => void;
  back: () => void;
  history: Route[];

  /** The day every practice surface anchors to, so all five look at the same
   *  episode rather than each fetching their own idea of "today". */
  day: number | null;
  setDay: (day: number | null) => void;

  story: Story | null;
  setStory: (story: Story | null) => void;

  voice: boolean;
  toggleVoice: () => void;

  transcript: boolean;
  toggleTranscript: () => void;

  /** Surface form the learner just tapped. Null closes the card. */
  tapped: string | null;
  setTapped: (word: string | null) => void;
}

export const useApp = create<AppStore>((set, get) => ({
  route: { name: "journey" },
  history: [],
  go: (route) => {
    const topLevel = route.name === "journey" || route.name === "codex"
      || route.name === "exam" || route.name === "me";
    set({
      route,
      history: topLevel ? [] : [...get().history, get().route],
      tapped: null,
    });
  },
  back: () => {
    const history = [...get().history];
    const previous = history.pop();
    set({ route: previous ?? { name: "journey" }, history, tapped: null });
  },

  day: null,
  setDay: (day) => set({ day }),

  story: null,
  setStory: (story) => set({ story }),

  voice: true,
  toggleVoice: () => set((s) => ({ voice: !s.voice })),

  transcript: false,
  toggleTranscript: () => set((s) => ({ transcript: !s.transcript })),

  tapped: null,
  setTapped: (tapped) => set({ tapped }),
}));
