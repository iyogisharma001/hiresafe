import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { MAX_CHARS } from "../lib/session";
import { OFFER } from "../test/fixtures";
import { Preview } from "./Preview";

function show(text: string) {
  const onConfirm = vi.fn();
  render(<Preview text={text} host="offer.example" onConfirm={onConfirm} onCancel={() => {}} />);
  const box = screen.getByLabelText<HTMLTextAreaElement>("Text from offer.example");
  const button = screen.getByRole<HTMLButtonElement>("button", { name: "Check this text" });
  return { box, button, onConfirm, user: userEvent.setup() };
}

test("shows the exact text and hands over what is left after editing", async () => {
  const { box, button, onConfirm, user } = show(OFFER);
  expect(box.value).toBe(OFFER);
  expect(onConfirm).not.toHaveBeenCalled();
  await user.type(box, " Edited.");
  await user.click(button);
  expect(onConfirm).toHaveBeenCalledExactlyOnceWith(`${OFFER} Edited.`);
});

test("text over 20,000 characters must be shortened first", async () => {
  const { box, button, user } = show("x".repeat(MAX_CHARS + 1));
  expect(screen.getByRole("alert").textContent).toContain("too long");
  expect(screen.getByText("20,001 of 20,000 characters")).toBeTruthy();
  expect(button.disabled).toBe(true);
  await user.type(box, "{Backspace}");
  expect(button.disabled).toBe(false);
});

test("text that is too short can't be sent", () => {
  const { button } = show("Apply now");
  expect(screen.getByRole("alert").textContent).toContain("too short");
  expect(button.disabled).toBe(true);
});
