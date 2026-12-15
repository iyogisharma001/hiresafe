import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import Home from "./page";

test("home page puts the checker on the first screen", () => {
  render(<Home />);
  expect(
    screen.getByRole("heading", { level: 1, name: "Check a job or internship offer" }),
  ).toBeDefined();
  expect(screen.getByLabelText("Paste the offer message or email")).toBeDefined();
  expect(screen.getByRole("button", { name: "Check this offer" })).toBeDefined();
});

test("every example is labelled fictional", () => {
  render(<Home />);
  const examples = screen.getAllByRole("button", { name: /example/i });
  expect(examples.length).toBe(3);
  for (const button of examples) expect(button.textContent).toMatch(/^Fictional example:/);
});
