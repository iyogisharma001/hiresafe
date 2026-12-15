import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { jsonResponse } from "@/test/fixtures";
import { push } from "@/test/setup";
import { CheckerForm } from "./CheckerForm";

test("too-short text shows an error and sends nothing", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(<CheckerForm />);
  fireEvent.change(screen.getByLabelText("Paste the offer message or email"), {
    target: { value: "hi" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Check this offer" }));
  expect(screen.getByRole("alert").textContent).toContain("Paste the full offer message");
  expect(fetchMock).not.toHaveBeenCalled();
});

test("example button fills the text box", () => {
  render(<CheckerForm />);
  fireEvent.click(screen.getByRole("button", { name: /Scam asking for a fee/ }));
  const box = screen.getByLabelText("Paste the offer message or email") as HTMLTextAreaElement;
  expect(box.value).toContain("MegaMart India");
});

test("submitting stores the deletion token and opens the report", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(jsonResponse({ id: "abc", status: "queued", deletion_token: "tok" }, 202)),
  );
  render(<CheckerForm />);
  fireEvent.click(screen.getByRole("button", { name: /Scam asking for a fee/ }));
  fireEvent.click(screen.getByRole("button", { name: "Check this offer" }));
  await waitFor(() => expect(push).toHaveBeenCalledWith("/report/abc"));
  expect(window.localStorage.getItem("hiresafe:deletion-token:abc")).toBe("tok");
});

test("API errors are shown in plain language", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      jsonResponse({ error: { code: "text_too_long", message: "This is too long.", request_id: "r" } }, 422),
    ),
  );
  render(<CheckerForm />);
  fireEvent.click(screen.getByRole("button", { name: /Scam asking for a fee/ }));
  fireEvent.click(screen.getByRole("button", { name: "Check this offer" }));
  expect((await screen.findByRole("alert")).textContent).toBe("This is too long.");
});

test("network failure shows a friendly message", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  render(<CheckerForm />);
  fireEvent.click(screen.getByRole("button", { name: /Scam asking for a fee/ }));
  fireEvent.click(screen.getByRole("button", { name: "Check this offer" }));
  expect((await screen.findByRole("alert")).textContent).toContain("couldn't reach HireSafe");
});
