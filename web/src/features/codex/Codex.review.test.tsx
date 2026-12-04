import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Codex as CodexData, CodexDay, Journey, JourneyDay } from "@/lib/types";
import { Codex } from "./Codex";

vi.mock("@/lib/speech", () => ({
  speak: () => Promise.resolve(),
}));

vi.mock("@/lib/api", () => ({
  api: { journey: vi.fn() },
}));

const COMPOUND = "Krankenversicherungskarte";

function storyDays(): CodexDay[] {
  return Array.from({ length: 60 }, (_, index) => {
    const day = index + 1;
    if (day === 1) return { day, written: true, title: "Ankunft", place: "Flughafen BER", people: ["Tom"] };
    if (day === 2) return { day, written: true, title: "Der Supermarkt", place: "Supermarkt", people: ["Lena"] };
    if (day === 3) return { day, written: false, place: "", people: [] };
    if (day === 4) return { day, written: true, title: "Weg", place: "Straße", people: [] };
    if (day === 12) return { day, written: true, title: COMPOUND, place: "Amt", people: [] };
    return { day, written: true, title: `Tag ${day}`, place: "Ort", people: [] };
  });
}

function journeyDay(day: number, state: JourneyDay["state"]): JourneyDay {
  return {
    day,
    title: `Titel ${day}`,
    title_en: day === 1 ? "Arrival at the airport" : "",
    mission: day === 1 ? "Get through passport control." : "",
    summary: "",
    written: day !== 3,
    setting: "",
    npc: "",
    theme: "",
    state,
    checkpoint: day % 5 === 0,
    turns_used: 0,
    turns_target: 6,
    new_words: 0,
  };
}

function journey(): Journey {
  return {
    today: 1,
    total_days: 60,
    words_to_b1: 10,
    due_today: 0,
    acts: [
      { id: 1, name: "Arrival", place: "Ankunft", from_day: 1, to_day: 10 },
      { id: 2, name: "First dates", place: "Erste Dates", from_day: 11, to_day: 20 },
      { id: 3, name: "Together", place: "Zusammen", from_day: 21, to_day: 30 },
      { id: 4, name: "Family", place: "Familie", from_day: 31, to_day: 40 },
      { id: 5, name: "Decisions", place: "Entscheidungen", from_day: 41, to_day: 50 },
      { id: 6, name: "The wedding", place: "Hochzeit", from_day: 51, to_day: 60 },
    ],
    days: Array.from({ length: 60 }, (_, index) => journeyDay(index + 1, index === 0 ? "today" : "locked")),
  };
}

const book: CodexData = {
  words: [],
  grammar: [],
  people: [
    { id: "lena", name: "Lena", role: "rival", about: "secret", first_day: 40, unlocked: false },
    { id: "tom", name: "Tom", role: "a colleague", about: "Works nearby.", first_day: 1, unlocked: true },
  ],
  places: [
    { id: "ber", name: "Flughafen BER", about: "The airport.", first_day: 1, unlocked: true },
  ],
  days: storyDays(),
  collected_words: 0,
  total_words: 10,
};

beforeEach(() => {
  useApp.setState({ route: { name: "codex" }, history: [], tapped: null });
  vi.mocked(api.journey).mockReset();
  vi.mocked(api.journey).mockResolvedValue(journey());
});

it("reads a written day and keeps a locked episode closed", async () => {
  const user = userEvent.setup();
  render(<Codex book={book} />);
  expect(await screen.findByRole("heading", { name: copy.journey.act(1, "Arrival") })).toBeInTheDocument();
  expect(screen.getByText(COMPOUND)).toBeInTheDocument();
  expect(screen.getByText("Arrival at the airport")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: copy.codex.openDay }));
  expect(useApp.getState().route).toEqual({ name: "day", day: 1 });

  await user.click(screen.getByRole("button", { name: "Day 2. Der Supermarkt" }));
  expect(screen.queryByRole("button", { name: copy.codex.openDay })).toBeNull();
  expect(screen.getByText(copy.codex.ahead)).toBeInTheDocument();
  expect(screen.queryByText("Get through passport control.")).toBeNull();
});

it("filters by day number and by ß written as ss", async () => {
  const user = userEvent.setup();
  render(<Codex book={book} />);
  const search = await screen.findByRole("searchbox", { name: copy.codex.search });
  await user.type(search, "2");
  expect(screen.getByRole("button", { name: "Day 2. Der Supermarkt" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Day 1. Ankunft" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Day 12. Krankenversicherungskarte" })).toBeNull();

  await user.clear(search);
  await user.type(search, "strasse");
  expect(screen.getByRole("button", { name: "Day 4. Weg" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Day 2. Der Supermarkt" })).toBeNull();
});

it("keeps an unwritten person unnamed and still lists all sixty days", async () => {
  const user = userEvent.setup();
  render(<Codex book={book} />);
  await user.click(await screen.findByRole("tab", { name: copy.codex.people }));
  expect(screen.getByText("???")).toBeInTheDocument();
  expect(screen.queryByText("rival")).toBeNull();
  expect(screen.queryByText("secret")).toBeNull();
  expect(screen.getAllByText("Tom").length).toBeGreaterThan(0);
  expect(screen.getByText("Works nearby.")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: copy.codex.byDay })).toBeInTheDocument();
  expect(screen.getAllByText(/Day \d+/).length).toBeGreaterThanOrEqual(60);

  await user.click(screen.getByRole("button", { name: copy.codex.day(1) }));
  expect(screen.getByRole("tab", { name: copy.codex.days })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("button", { name: "Day 1. Ankunft" })).toHaveAttribute("aria-pressed", "true");
});
