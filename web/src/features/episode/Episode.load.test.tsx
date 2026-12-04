import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Story } from "@/lib/types";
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

beforeEach(() => {
  vi.mocked(api.story).mockReset();
  vi.mocked(api.speak).mockReset();
  vi.mocked(api.reply).mockReset();
});

it("retries a story that did not load", async () => {
  vi.mocked(api.story).mockRejectedValueOnce(new Error("offline"));
  vi.mocked(api.story).mockResolvedValueOnce(story);
  const user = userEvent.setup();
  render(<Episode day={1} />);
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.status.failed);
  await user.click(screen.getByRole("button", { name: copy.status.retry }));
  expect(await screen.findByPlaceholderText(copy.episode.placeholder)).toBeInTheDocument();
  expect(api.story).toHaveBeenCalledTimes(2);
});
