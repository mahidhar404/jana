import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { DayDetail, Journey, Story, StoryTurn } from "@/lib/types";
import { ActivityRack } from "@/features/day/ActivityRack";
import { Episode } from "@/features/episode/Episode";
import { Episode3D } from "@/features/episode/Episode3D";
import { Head } from "@/features/exam/shared";
import { JourneyMap } from "./JourneyMap";

vi.mock("motion/react", () => {
  const passthrough = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  return { motion: new Proxy({}, { get: () => passthrough }) };
});

vi.mock("@/features/episode/Stage3D", () => ({
  Stage3D: () => null,
  PALETTES: { learner: {}, friend: {}, doctor: {}, officer: {} },
}));

vi.mock("@/lib/speech", () => ({
  canListen: () => false,
  listen: () => null,
  say: () => Promise.resolve(),
  stopSpeaking: () => {},
  speak: () => Promise.resolve(),
}));

vi.mock("@/lib/api", () => ({
  api: {
    lookupBatch: vi.fn().mockResolvedValue({ glosses: {} }),
    glossary: vi.fn().mockResolvedValue({ glosses: {} }),
    story: vi.fn(),
    speak: vi.fn(),
    reply: vi.fn(),
  },
}));

const journey: Journey = {
  today: 1,
  total_days: 60,
  words_to_b1: 2400,
  due_today: 0,
  acts: [{ id: 1, name: "Arrival", place: "Ankunft", from_day: 1, to_day: 1 }],
  days: [{
    day: 1,
    title: "Ankunft in Berlin",
    title_en: "Arrival in Berlin",
    mission: "Get through passport control.",
    summary: "",
    written: true,
    setting: "Flughafen BER",
    npc: "Beamtin",
    theme: "Ankommen",
    state: "today",
    checkpoint: false,
    turns_used: 0,
    turns_target: 6,
    new_words: 8,
  }],
};

const detail: DayDetail = {
  day: journey.days[0]!,
  act: journey.acts[0]!,
  new_words: [],
  due_today: 0,
  due_at_risk: 0,
  activities: [
    { kind: "episode", hero: true, minutes: 8, turns: 6, who: "Beamtin", cta: "start" },
    { kind: "vocabulary", hero: false, minutes: 4, count: 8, who: "Beamtin" },
    { kind: "listening", hero: false, minutes: 6 },
  ],
};

const line: StoryTurn = {
  speaker: "npc",
  de: "Ihren Pass, bitte.",
  en: "Your passport, please.",
  correction: "",
  learner_input: "",
  input_lang: "",
  ord: 1,
  provenance: "remote",
  validated: true,
  new_words: [],
};

const story: Story = {
  day_number: 1,
  title: "Ankunft in Berlin",
  setting: "Flughafen BER",
  npc: "Beamtin",
  theme: "Ankommen",
  status: "open",
  turns: [line],
  turns_used: 1,
  turns_target: 6,
  complete: false,
  title_en: "Arrival in Berlin",
  mission: "Get through passport control.",
  side_missions: [],
  cliffhanger: "",
};

beforeEach(() => {
  vi.mocked(api.story).mockResolvedValue({ ...story, turns: [] });
});

it("says each line advances today's mission", async () => {
  render(<Episode day={1} />);
  expect(await screen.findByText(copy.journey.mission, { exact: false })).toBeInTheDocument();
  expect(screen.getByText(/Get through passport control/)).toBeInTheDocument();
  expect(screen.getByText(copy.episode.hint)).toBeInTheDocument();
});

it("tells the map that speaking advances the mission, with German above English", () => {
  render(<JourneyMap journey={journey} />);
  expect(screen.getByText(copy.journey.lead)).toBeInTheDocument();
  const head = document.querySelector(".act__head");
  const text = head?.textContent ?? "";
  expect(text.indexOf("Ankunft")).toBeGreaterThanOrEqual(0);
  expect(text.indexOf("Ankunft")).toBeLessThan(text.indexOf("Act I"));
});

it("frames the episode as the mission and the other cards as word practice", () => {
  render(<ActivityRack detail={detail} />);
  expect(screen.getByText(copy.activities.episode)).toBeInTheDocument();
  expect(screen.getByText(copy.journey.start)).toBeInTheDocument();
  expect(screen.getByText(copy.activities.vocabularyBlurb(8, "Beamtin"))).toBeInTheDocument();
  expect(screen.getByText(copy.activities.listeningBlurb)).toBeInTheDocument();
});

it("keeps the English line under the German on the episode plate", () => {
  render(<Episode3D story={story} activeTurn={0} awaitingInput={false} showCue={false} />);
  const plate = document.querySelector(".plate");
  expect(plate).not.toBeNull();
  const html = plate?.innerHTML ?? "";
  expect(html.indexOf("plate__de")).toBeLessThan(html.indexOf("plate__en"));
  expect(screen.getByText("Your passport, please.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /english/i })).not.toBeInTheDocument();
  const title = document.querySelector(".ep__title");
  const titleText = title?.textContent ?? "";
  expect(titleText.indexOf("Ankunft in Berlin")).toBeLessThan(titleText.indexOf("Arrival in Berlin"));
});

it("puts the exam instruction's English under its German", () => {
  render(
    <Head instructionDe="Lesen Sie den Text." instructionEn="Read the text.">
      <p>task</p>
    </Head>,
  );
  const pair = document.querySelector(".exam__pair");
  const text = pair?.textContent ?? "";
  expect(text.indexOf("Lesen Sie den Text.")).toBeLessThan(text.indexOf("Read the text."));
});
