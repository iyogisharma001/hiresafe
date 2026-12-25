import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { StatusView } from "./StatusView";

const OK = {
  status: "ok",
  database: "ok",
  worker: "alive",
  retention: "ok",
  last_retention_run: "2026-12-22T06:07:00Z",
  checks_today: 12,
  ai_reading: "off",
  visitor_ip: "proxy_header",
};

function answer(body: object) {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(body)));
}

afterEach(() => vi.unstubAllGlobals());

test("shows that every part works, with the retention time in India", async () => {
  answer(OK);
  render(<StatusView />);
  expect(await screen.findByText("Everything is working")).toBeDefined();
  expect(screen.getByText("Alive")).toBeDefined();
  expect(screen.getByText(/22 Dec.*11:37/i)).toBeDefined();
  expect(screen.getByText("12")).toBeDefined();
  expect(screen.getByText("Read from the hosting proxy")).toBeDefined();
});

test("names the parts that have a problem", async () => {
  answer({
    ...OK,
    status: "problem",
    worker: "not_running",
    retention: "late",
    last_retention_run: null,
  });
  render(<StatusView />);
  expect(await screen.findByText("Something needs attention")).toBeDefined();
  expect(screen.getByText("Not running")).toBeDefined();
  expect(screen.getByText("Never (late)")).toBeDefined();
});

test("says when the server can't be reached", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("down"))));
  render(<StatusView />);
  expect((await screen.findByRole("alert")).textContent).toMatch(/couldn't reach HireSafe/);
});
