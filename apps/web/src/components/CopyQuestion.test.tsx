import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { CopyQuestion } from "./CopyQuestion";

const QUESTION =
  "Before I continue, please confirm in writing: is there any fee, deposit or paid training at any stage?";

test("copy button works with the keyboard (Tab then Enter)", async () => {
  const user = userEvent.setup();
  render(<CopyQuestion question={QUESTION} />);
  await user.tab();
  const button = screen.getByRole("button", { name: "Copy question" });
  expect(document.activeElement).toBe(button);
  await user.keyboard("{Enter}");
  expect(await navigator.clipboard.readText()).toBe(QUESTION);
  expect(screen.getByRole("status").textContent).toContain("Copied");
});

test("copy button also works with the Space key", async () => {
  const user = userEvent.setup();
  render(<CopyQuestion question={QUESTION} />);
  await user.tab();
  await user.keyboard(" ");
  expect(await navigator.clipboard.readText()).toBe(QUESTION);
});

test("if the clipboard is blocked, the text is selected and the user is told", async () => {
  const user = userEvent.setup();
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText: () => Promise.reject(new Error("blocked")) },
  });
  render(<CopyQuestion question={QUESTION} />);
  await user.click(screen.getByRole("button", { name: "Copy question" }));
  expect(screen.getByRole("status").textContent).toContain("press Ctrl+C");
  expect(window.getSelection()?.toString()).toBe(QUESTION);
});
