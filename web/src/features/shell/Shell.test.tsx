import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import { Shell } from "./Shell";

vi.mock("motion/react", () => {
  const passthrough = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  return { motion: new Proxy({}, { get: () => passthrough }) };
});

vi.mock("@/lib/api", () => ({
  api: {
    stats: vi.fn(),
    health: vi.fn(),
  },
}));

beforeEach(() => {
  vi.mocked(api.stats).mockReset();
  vi.mocked(api.health).mockReset();
});

it("shows a retry when the top bar cannot load", async () => {
  vi.mocked(api.stats).mockRejectedValue(new Error("offline"));
  vi.mocked(api.health).mockRejectedValue(new Error("offline"));
  render(<Shell><p>child</p></Shell>);
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.status.failed);
  expect(screen.getByText("child")).toBeInTheDocument();
  vi.mocked(api.stats).mockResolvedValue({
    items: 1, tracked: 1, due: 3, attempts: 0, sessions: 0,
    exam_date: "2027-01-07", predicted_items_on_exam_day: 0, strong_on_exam_day: 0,
  });
  vi.mocked(api.health).mockResolvedValue({
    deepseek: { up: true, model: "deepseek-chat" },
    gemma: { up: false, model: "" },
  });
  await userEvent.setup().click(screen.getByRole("alert"));
  expect(await screen.findByText(copy.status.due(3))).toBeInTheDocument();
});
