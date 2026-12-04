import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { copy } from "@/lib/copy";
import type { Story } from "@/lib/types";
import { Episode3D } from "./Episode3D";

vi.mock("./Stage3D", () => ({
  Stage3D: () => null,
  PALETTES: { learner: {}, friend: {}, doctor: {}, officer: {} },
}));

const story: Story = {
  day_number: 2,
  title: "Die Wohnung",
  setting: "Wohnung",
  npc: "Lena",
  theme: "Wohnen",
  status: "open",
  turns: [{
    speaker: "npc",
    de: "Willkommen in der Wohnung.",
    en: "Welcome to the flat.",
    correction: "",
    learner_input: "",
    input_lang: "",
    ord: 1,
    provenance: "template",
    validated: true,
    new_words: [],
  }],
  turns_used: 0,
  turns_target: 12,
  complete: false,
  title_en: "The flat",
  mission: "",
  side_missions: [],
  cliffhanger: "",
};

it("keeps the day's turn target on the scene and English under the German line", async () => {
  const user = userEvent.setup();
  render(
    <Episode3D story={story} activeTurn={0} awaitingInput={false} showCue={false} />,
  );
  expect(screen.getByText(copy.episode.turnOf(0, 12))).toBeInTheDocument();
  expect(screen.getByText(/Willkommen/)).toBeInTheDocument();
  expect(screen.queryByText("Welcome to the flat.")).toBeNull();
  await user.click(screen.getByRole("button", { name: copy.episode.showEnglish }));
  const english = screen.getByText("Welcome to the flat.");
  const german = screen.getByText(/Willkommen/);
  expect(german.compareDocumentPosition(english) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});
