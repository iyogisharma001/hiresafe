import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { jsonResponse, makeCheck } from "@/test/fixtures";
import { setParams } from "@/test/setup";
import { ReportView } from "./ReportView";

const ID = "6f1c2d3e-0000-4000-8000-000000000000";

test("polls until the check is complete, then shows the report", async () => {
  setParams({ id: ID });
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(jsonResponse(makeCheck({ status: "queued", report: null })))
    .mockResolvedValueOnce(jsonResponse(makeCheck()));
  vi.stubGlobal("fetch", fetchMock);
  render(<ReportView />);
  expect(await screen.findByText(/in the queue/)).toBeDefined();
  expect(await screen.findByText("High risk", {}, { timeout: 3000 })).toBeDefined();
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

test("unknown or deleted checks show a not-found state", async () => {
  setParams({ id: ID });
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      jsonResponse({ error: { code: "not_found", message: "x", request_id: "r" } }, 404),
    ),
  );
  render(<ReportView />);
  expect(await screen.findByText("Check not found")).toBeDefined();
});

test("failed checks show a clear error state", async () => {
  setParams({ id: ID });
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      jsonResponse(makeCheck({ status: "failed", report: null, error_code: "analysis_failed" })),
    ),
  );
  render(<ReportView />);
  expect(await screen.findByText("We couldn't finish this check")).toBeDefined();
});

test("delete button appears only in the browser that created the check", async () => {
  setParams({ id: ID });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(makeCheck())));
  window.localStorage.setItem(`hiresafe:deletion-token:${ID}`, "tok");
  render(<ReportView />);
  expect(await screen.findByRole("button", { name: "Delete this check" })).toBeDefined();
});

test("an outage is shown while it keeps trying, and the report appears afterwards", async () => {
  setParams({ id: ID });
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockRejectedValueOnce(new TypeError("down"))
      .mockResolvedValueOnce(jsonResponse(makeCheck())),
  );
  render(<ReportView />);
  expect(await screen.findByText(/can't reach HireSafe right now/)).toBeDefined();
  expect(await screen.findByText("High risk", {}, { timeout: 3000 })).toBeDefined();
  expect(screen.getByRole("button", { name: "Copy report link" })).toBeDefined();
});
