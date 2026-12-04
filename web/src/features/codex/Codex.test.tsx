import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { copy } from "@/lib/copy";
import type { Codex as CodexData, CodexDay } from "@/lib/types";
import { Codex } from "./Codex";

function days(): CodexDay[] {
  return Array.from({ length: 60 }, (_, i) => {
    const day = i + 1;
    if (day === 1) {
      return {
        day,
        written: true,
        title: "Ankunft",
        place: "Flughafen BER",
        people: ["Frau Schulz"],
      };
    }
    return { day, written: false, place: "", people: [] };
  });
}

const book: CodexData = {
  words: [],
  grammar: [],
  people: [
    {
      id: "frau_schulz",
      name: "Frau Schulz",
      role: "his landlady",
      about: "She lets the room.",
      first_day: 1,
      unlocked: true,
    },
    {
      id: "mia",
      name: "Mia",
      role: "a neighbour",
      about: "",
      first_day: 3,
      unlocked: false,
    },
  ],
  places: [
    {
      id: "ber",
      name: "Flughafen BER",
      about: "The airport.",
      first_day: 1,
      unlocked: true,
    },
    {
      id: "spaeti",
      name: "Späti",
      about: "",
      first_day: 8,
      unlocked: false,
    },
  ],
  days: days(),
  collected_words: 0,
  total_words: 0,
};

it("lists every story day and hides an unwritten one", async () => {
  const user = userEvent.setup();
  render(<Codex book={book} />);
  await user.click(screen.getByRole("button", { name: copy.codex.people }));

  const roster = screen.getByRole("region", { name: copy.codex.byDay });
  expect(roster.querySelectorAll("li")).toHaveLength(60);
  expect(screen.getByText("Day 1 · Ankunft")).toBeInTheDocument();
  expect(screen.getAllByText("Frau Schulz").length).toBeGreaterThan(0);
  expect(screen.getByText("Flughafen BER")).toBeInTheDocument();
  const unwritten = screen.getByText("Day 2").closest("li");
  expect(unwritten).toHaveClass("is-locked");
  expect(unwritten).toHaveTextContent(copy.codex.unwrittenDay);
  expect(screen.getAllByText(copy.codex.unwrittenDay)).toHaveLength(59);

  expect(screen.getByRole("heading", { name: copy.codex.cast })).toBeInTheDocument();
  expect(screen.getByText("She lets the room.")).toBeInTheDocument();
  const locked = screen.getByText("???").closest("li");
  expect(locked).toHaveClass("is-locked");
  expect(locked).toHaveTextContent(copy.codex.neverSeen);

  await user.click(screen.getByRole("button", { name: copy.codex.places }));
  const places = screen.getByRole("region", { name: copy.codex.byDay });
  expect(places.querySelectorAll("li")).toHaveLength(60);
  expect(screen.getByRole("heading", { name: copy.codex.locations })).toBeInTheDocument();
  expect(screen.getAllByText("???").length).toBeGreaterThan(0);
});
