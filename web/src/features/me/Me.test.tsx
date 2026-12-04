import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { copy } from "@/lib/copy";
import type { Stats } from "@/lib/types";
import { Me } from "./Me";

vi.mock("@/lib/api", () => ({
  api: {
    stats: vi.fn(),
    health: vi.fn(),
  },
}));

const stats: Stats = {
  items: 10,
  tracked: 4,
  due: 2,
  attempts: 8,
  sessions: 1,
  exam_date: "2027-01-07",
  predicted_items_on_exam_day: 3,
  strong_on_exam_day: 1,
};

beforeEach(() => {
  vi.mocked(api.stats).mockReset();
  vi.mocked(api.health).mockReset();
  vi.mocked(api.health).mockResolvedValue({
    deepseek: { up: true, model: "deepseek-chat" },
    gemma: { up: false, model: "" },
  });
});

it("shows the failure and retries a stats load", async () => {
  vi.mocked(api.stats).mockRejectedValueOnce(new Error("offline"));
  vi.mocked(api.stats).mockResolvedValueOnce(stats);
  const user = userEvent.setup();
  render(<Me />);
  expect(await screen.findByRole("alert")).toHaveTextContent(copy.status.failed);
  await user.click(screen.getByRole("button", { name: copy.status.retry }));
  expect(await screen.findByText(copy.me.dueNow)).toBeInTheDocument();
  expect(api.stats).toHaveBeenCalledTimes(2);
});
