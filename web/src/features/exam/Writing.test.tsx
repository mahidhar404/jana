import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { Writing } from "./Writing";

vi.mock("@/lib/speech", () => ({
  stopSpeaking: () => {},
  speak: () => Promise.resolve(),
  say: () => Promise.resolve(),
  canListen: () => false,
  listen: () => null,
}));

vi.mock("@/lib/api", () => ({
  api: { teil: vi.fn() },
}));

beforeEach(() => {
  vi.mocked(api.teil).mockReset();
});

it("keeps the failure on screen when a Teil does not load", async () => {
  vi.mocked(api.teil).mockRejectedValueOnce(new Error("offline"));
  vi.mocked(api.teil).mockResolvedValueOnce({
    modul: "schreiben",
    teil: 3,
    body: { instruction_de: "Schreiben Sie eine E-Mail über Ihre Aufenthaltserlaubnis." },
    exercise_id: 1,
    instruction_de: "Schreiben Sie.",
    instruction_en: "Write.",
  });
  const user = userEvent.setup();
  render(<Writing />);
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.status.failed);
  await user.click(screen.getByRole("button", { name: copy.status.retry }));
  expect(await screen.findByText(/Aufenthaltserlaubnis/)).toBeInTheDocument();
});
