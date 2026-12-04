import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Flashcard } from "@/lib/types";
import { Flashcards } from "./Flashcards";

vi.mock("@/lib/api", () => ({
  api: {
    flashcards: vi.fn(),
    grade: vi.fn(),
  },
}));

const LEMMA = "Aufenthaltserlaubnis";

const card: Flashcard = {
  item_id: 7,
  lemma: LEMMA,
  en: "residence permit",
  gender: null,
  glyph: null,
  context_de: null,
  context_en: null,
  rung: 1,
  stability_days: null,
};

beforeEach(() => {
  vi.mocked(api.flashcards).mockReset();
  vi.mocked(api.grade).mockReset();
  vi.mocked(api.flashcards).mockResolvedValue([card]);
});

it("stays on the card and shows the error when the grade fails", async () => {
  vi.mocked(api.grade).mockRejectedValue(new Error("offline"));
  const user = userEvent.setup();
  render(<Flashcards />);
  await user.click(await screen.findByText(copy.vocab.flip));
  await user.click(screen.getByRole("button", { name: /Again/ }));
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.vocab.gradeFailed);
  // Both faces stay mounted; the deck has not advanced to the next card.
  expect(screen.getAllByText(LEMMA)).toHaveLength(2);
  expect(screen.getByText(copy.vocab.remaining(1, 1))).toBeInTheDocument();
  expect(screen.queryByText(copy.me.nothingDue)).toBeNull();
  expect(api.grade).toHaveBeenCalledTimes(1);
  expect(api.grade).toHaveBeenCalledWith(7, 1);
});

it("shows a retry when the deck fails to load", async () => {
  vi.mocked(api.flashcards).mockRejectedValue(new Error("offline"));
  const user = userEvent.setup();
  render(<Flashcards />);
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.status.failed);
  expect(screen.queryByText(copy.me.nothingDue)).toBeNull();
  vi.mocked(api.flashcards).mockResolvedValue([card]);
  await user.click(screen.getByRole("button", { name: copy.status.retry }));
  expect(await screen.findAllByText(LEMMA)).toHaveLength(2);
});

it("advances after a grade is saved", async () => {
  vi.mocked(api.grade).mockResolvedValue({ due_at: "2026-12-05", stability_days: 1 });
  const user = userEvent.setup();
  render(<Flashcards />);
  await user.click(await screen.findByText(copy.vocab.flip));
  await user.click(screen.getByRole("button", { name: /Again/ }));
  expect(await screen.findByText(copy.me.nothingDue)).toBeInTheDocument();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(LEMMA)).toBeNull();
});
