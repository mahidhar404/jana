import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { Listening } from "./Listening";
import { Reading } from "./Reading";
import { Speaking } from "./Speaking";
import { Writing } from "./Writing";

vi.mock("@/lib/speech", () => ({
  stopSpeaking: () => {},
  speak: () => Promise.resolve(),
  say: () => Promise.resolve({ source: "local" }),
  canListen: () => false,
  listen: () => null,
}));

vi.mock("@/lib/api", () => ({
  api: {
    teil: vi.fn(),
    hoerenReal: vi.fn(),
    lookupBatch: vi.fn(),
    glossary: vi.fn(),
  },
}));

const DE = {
  lesen: "Lesen Sie die Anzeigen und die Situationen.",
  hoeren: "Hören Sie den Text einmal.",
  schreiben: "Schreiben Sie eine formelle Nachricht.",
  sprechen: "Stellen Sie zwei Fragen zur Präsentation.",
} as const;

const EN = {
  lesen: "Read the ads and the situations.",
  hoeren: "Listen to the text once.",
  schreiben: "Write a formal message.",
  sprechen: "Ask two questions about the presentation.",
} as const;

function englishFollows(german: string, english: string) {
  const de = screen.getByText(german);
  const en = screen.getByText(english);
  expect(de.compareDocumentPosition(en) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
}

it("shows the English instruction under the German on every exam part", async () => {
  vi.mocked(api.teil).mockImplementation(async (modul) => ({
    modul,
    teil: modul === "hoeren" ? 2 : 3,
    exercise_id: 1,
    instruction_de: DE[modul],
    instruction_en: EN[modul],
    body: {},
  }));
  vi.mocked(api.hoerenReal).mockRejectedValue(new Error("offline"));
  const user = userEvent.setup();
  const day = 4;

  const reading = render(<Reading day={day} />);
  expect(await screen.findByText(DE.lesen)).toBeInTheDocument();
  englishFollows(DE.lesen, EN.lesen);
  expect(screen.getByText(copy.activities.fromDay(day))).toBeInTheDocument();
  reading.unmount();

  const writing = render(<Writing day={day} />);
  expect(await screen.findByText(DE.schreiben)).toBeInTheDocument();
  englishFollows(DE.schreiben, EN.schreiben);
  expect(screen.getByText(copy.activities.fromDay(day))).toBeInTheDocument();
  writing.unmount();

  const speaking = render(<Speaking day={day} />);
  expect(await screen.findByText(DE.sprechen)).toBeInTheDocument();
  englishFollows(DE.sprechen, EN.sprechen);
  expect(screen.getByText(copy.activities.fromDay(day))).toBeInTheDocument();
  speaking.unmount();

  render(<Listening day={day} />);
  await user.click(screen.getByRole("button", { name: copy.modules.part(2) }));
  expect(await screen.findByText(DE.hoeren)).toBeInTheDocument();
  englishFollows(DE.hoeren, EN.hoeren);
  expect(screen.getByText(copy.activities.fromDay(day))).toBeInTheDocument();
});

it("shows English under a German exam option when the payload has both", async () => {
  vi.mocked(api.teil).mockResolvedValue({
    modul: "lesen",
    teil: 5,
    exercise_id: 2,
    instruction_de: DE.lesen,
    instruction_en: EN.lesen,
    body: {
      rules: ["Bitte sind Sie nach 22 Uhr leise."],
      questions: [{
        de: "Wann muss man leise sein?",
        en: "When must one be quiet?",
        options: [
          { de: "nach 22 Uhr", en: "after 10 p.m." },
          "immer",
        ],
        answer: "nach 22 Uhr",
      }],
    },
  });
  const user = userEvent.setup();
  render(<Reading day={4} />);
  await user.click(await screen.findByRole("button", { name: copy.modules.part(5) }));
  expect(await screen.findByText("When must one be quiet?")).toBeInTheDocument();
  const question = document.querySelector(".question .de");
  const questionEn = document.querySelector(".question > .opt__en");
  expect(question?.textContent).toContain("Wann muss man leise sein?");
  expect(questionEn?.textContent).toBe("When must one be quiet?");
  expect(
    question!.compareDocumentPosition(questionEn!) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  englishFollows("nach 22 Uhr", "after 10 p.m.");
  const plain = screen.getByRole("button", { name: "immer" });
  expect(plain.querySelector(".opt__en")).toBeNull();
});
