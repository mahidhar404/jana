import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { useApp } from "@/app/store";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { SpeakResult, Story, StoryTurn } from "@/lib/types";
import { Episode } from "./Episode";

vi.mock("./Episode3D", () => ({ Episode3D: () => null }));

vi.mock("@/lib/speech", () => ({
  canListen: () => false,
  listen: () => null,
  say: () => Promise.resolve(),
  stopSpeaking: () => {},
  speak: () => Promise.resolve(),
}));

vi.mock("@/lib/api", () => ({
  api: {
    story: vi.fn(),
    speak: vi.fn(),
    reply: vi.fn(),
  },
}));

const LINE = "Ich möchte eine Aufenthaltserlaubnis beantragen.";

const story: Story = {
  day_number: 1,
  title: "Ankunft",
  setting: "Flughafen BER",
  npc: "Beamtin",
  theme: "Ankommen",
  status: "open",
  turns: [],
  turns_used: 0,
  turns_target: 6,
  complete: false,
  title_en: "Arrival",
  mission: "Get through passport control.",
  side_missions: [],
  cliffhanger: "",
};

function turn(de: string): StoryTurn {
  return {
    speaker: "learner",
    de,
    en: "I would like to apply for a residence permit.",
    correction: "",
    learner_input: de,
    input_lang: "de",
    ord: 1,
    provenance: "remote",
    validated: true,
    new_words: [],
  };
}

beforeEach(() => {
  useApp.setState({ voice: true, transcript: false, tapped: null });
  vi.mocked(api.story).mockReset();
  vi.mocked(api.speak).mockReset();
  vi.mocked(api.reply).mockReset();
  vi.mocked(api.story).mockResolvedValue(story);
});

it("keeps the draft when the send fails", async () => {
  vi.mocked(api.speak).mockRejectedValue(new Error("offline"));
  const user = userEvent.setup();
  render(<Episode day={1} />);
  const input = await screen.findByPlaceholderText(copy.episode.placeholder);
  await user.type(input, LINE);
  await user.click(screen.getByRole("button", { name: copy.episode.sayIt }));
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.episode.sendFailed);
  expect(input).toHaveValue(LINE);
  expect(input).toBeEnabled();
  expect(api.speak).toHaveBeenCalledTimes(1);
  expect(api.speak).toHaveBeenCalledWith(LINE, 1);
});

it("shows German and English options and the day's targets", async () => {
  vi.mocked(api.story).mockResolvedValue({
    ...story,
    turns_used: 2,
    turns_target: 12,
    targets: [{ de: "die Wohnung", en: "the flat" }],
    options: [{ de: "Ja, bitte.", en: "Yes, please.", target: "" }],
  });
  vi.mocked(api.speak).mockResolvedValue({
    turn: turn("Ja, bitte."),
    day_number: 1,
    turns_used: 3,
    turns_target: 12,
  });
  vi.mocked(api.reply).mockResolvedValue({
    turn: { ...turn("Gern."), speaker: "npc" },
    day_number: 1,
    turns_used: 3,
    turns_target: 12,
  });
  const user = userEvent.setup();
  render(<Episode day={1} />);
  expect(await screen.findByText(copy.episode.turnOf(2, 12))).toBeInTheDocument();
  const target = screen.getByRole("list", { name: copy.episode.targets });
  const german = screen.getByText("die Wohnung");
  const english = screen.getByText("the flat");
  expect(target).toContainElement(german);
  expect(german.compareDocumentPosition(english) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  const choice = screen.getByRole("button", { name: /Ja, bitte/ });
  expect(choice).toHaveTextContent("Yes, please.");
  const optionDe = screen.getByText("Ja, bitte.");
  const optionEn = screen.getByText("Yes, please.");
  expect(optionDe.compareDocumentPosition(optionEn) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  await user.click(choice);
  expect(api.speak).toHaveBeenCalledWith("Ja, bitte.", 1);
});

it("clears the draft after the line is accepted", async () => {
  const spoken: SpeakResult = {
    turn: turn(LINE),
    day_number: 1,
    turns_used: 1,
    turns_target: 6,
  };
  vi.mocked(api.speak).mockResolvedValue(spoken);
  vi.mocked(api.reply).mockResolvedValue({
    turn: { ...turn("Ihren Pass, bitte."), speaker: "npc" },
    day_number: 1,
    turns_used: 1,
    turns_target: 6,
  });
  const user = userEvent.setup();
  render(<Episode day={1} />);
  const input = await screen.findByPlaceholderText(copy.episode.placeholder);
  await user.type(input, LINE);
  await user.click(screen.getByRole("button", { name: copy.episode.sayIt }));
  expect(await screen.findByRole("button", { name: copy.episode.theirTurn })).toBeInTheDocument();
  expect(input).toHaveValue("");
  expect(screen.queryByRole("alert")).toBeNull();
});

it("sends a speak option that uses today's word", async () => {
  vi.mocked(api.story).mockResolvedValue({
    ...story,
    options: [{ de: "Wo ist das Brot?", en: "Where is the bread?", target: "das Brot" }],
  });
  vi.mocked(api.speak).mockResolvedValue({
    turn: turn("Wo ist das Brot?"),
    day_number: 1,
    turns_used: 1,
    turns_target: 6,
    options: [],
  });
  vi.mocked(api.reply).mockResolvedValue({
    turn: { ...turn("Hier ist das Brot."), speaker: "npc" },
    day_number: 1,
    turns_used: 1,
    turns_target: 6,
    options: [],
  });
  const user = userEvent.setup();
  render(<Episode day={1} />);
  await user.click(await screen.findByRole("button", { name: /Wo ist das Brot/ }));
  expect(api.speak).toHaveBeenCalledWith("Wo ist das Brot?", 1);
});
