import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { Choices } from "./shared";

it("puts each option's English from the parallel list under its German", async () => {
  const onPick = vi.fn();
  render(
    <Choices options={["richtig", "falsch"]} optionsEn={["right", "wrong"]} onPick={onPick} />,
  );
  const right = screen.getByRole("button", { name: /richtig/ });
  expect(right).toHaveTextContent("right");
  const german = screen.getByText("richtig");
  const english = screen.getByText("right");
  expect(german.compareDocumentPosition(english) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  // The German is what is graded; picking sends it, not the English.
  await userEvent.setup().click(right);
  expect(onPick).toHaveBeenCalledWith("richtig");
});

it("marks the right and the wrong pick once answered, and locks the options", () => {
  render(
    <Choices options={["richtig", "falsch"]} picked="falsch" answer="richtig" onPick={() => {}} />,
  );
  expect(screen.getByRole("button", { name: "richtig" })).toHaveClass("is-right");
  expect(screen.getByRole("button", { name: "falsch" })).toHaveClass("is-wrong");
  expect(screen.getByRole("button", { name: "falsch" })).toBeDisabled();
});
