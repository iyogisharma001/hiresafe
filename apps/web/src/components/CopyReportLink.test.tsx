import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { CopyReportLink } from "./CopyReportLink";

test("copies the report address with the keyboard and warns who can open it", async () => {
  const user = userEvent.setup();
  render(<CopyReportLink />);
  expect(screen.getByText(/Anyone with this link can open the report/)).toBeDefined();
  await user.tab();
  await user.keyboard("{Enter}");
  expect(await screen.findByText("Link copied.")).toBeDefined();
  expect(await navigator.clipboard.readText()).toBe(window.location.href);
});

test("points to the address bar when copying is blocked", async () => {
  const user = userEvent.setup();
  vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("blocked"));
  render(<CopyReportLink />);
  await user.click(screen.getByRole("button", { name: "Copy report link" }));
  expect(await screen.findByText(/copy the address from your browser/)).toBeDefined();
});
