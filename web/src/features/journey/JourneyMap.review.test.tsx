import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { useApp } from "@/app/store";
import { copy } from "@/lib/copy";
import type { Journey } from "@/lib/types";
import { JourneyMap } from "./JourneyMap";

vi.mock("motion/react", () => {
  const passthrough = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  return { motion: new Proxy({}, { get: () => passthrough }) };
});

const journey: Journey = {
  today: 1,
  total_days: 60,
  words_to_b1: 12,
  due_today: 0,
  acts: [{ id: 1, name: "Arrival", place: "Ankunft", from_day: 1, to_day: 1 }],
  days: [{
    day: 1,
    title: "Ankunft",
    title_en: "Arrival",
    mission: "Get through passport control.",
    summary: "",
    written: true,
    setting: "Flughafen BER",
    npc: "Beamtin",
    theme: "Reisen",
    state: "today",
    checkpoint: false,
    turns_used: 0,
    turns_target: 6,
    new_words: 0,
  }],
};

beforeEach(() => {
  Element.prototype.scrollIntoView = () => {};
  useApp.setState({ route: { name: "journey" }, history: [], tapped: null });
});

it("opens the story review from the journey", async () => {
  render(<JourneyMap journey={journey} />);
  await userEvent.setup().click(screen.getByRole("button", { name: copy.journey.reviewStory }));
  expect(useApp.getState().route).toEqual({ name: "codex", focus: "days" });
});
