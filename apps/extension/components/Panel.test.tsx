import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { browser } from "wxt/browser";
import { rememberNoticeAccepted } from "../lib/consent";
import type { TakenText } from "../lib/messages";
import { ID, OFFER, OTHER_OFFER, created, json, makeCheck, makeReport } from "../test/fixtures";
import { Panel } from "./Panel";

const fetchMock = vi.fn<typeof fetch>();
const takeText = vi.fn<() => Promise<TakenText | undefined>>();
const event = { addListener: () => {}, removeListener: () => {} };
let announce: (message: unknown) => void;

beforeEach(() => {
  fetchMock.mockReset();
  rememberNoticeAccepted();
  takeText.mockReset().mockResolvedValue(null);
  vi.stubGlobal("fetch", fetchMock);
  Object.assign(browser, {
    tabs: { onActivated: event, onUpdated: event },
    windows: { getCurrent: async () => ({ id: 1 }) },
    runtime: {
      sendMessage: takeText,
      onMessage: {
        addListener: (l: (message: unknown) => void) => (announce = l),
        removeListener: () => {},
      },
    },
  });
});

function answerWith(check = makeCheck()) {
  fetchMock.mockImplementation(async (_url, init) =>
    init?.method === "POST" ? created() : init?.method === "DELETE" ? new Response(null, { status: 204 }) : json(check),
  );
}

const click = (clickId: string, windowId = 1) =>
  act(async () => announce({ type: "text-ready", windowId, clickId, what: "selection" }));

test("opened without text, it explains what to do and where the text goes", async () => {
  render(<Panel />);
  expect(await screen.findByText(/Select the text again/)).toBeTruthy();
  expect(screen.getByText(/it is sent to HireSafe\. Personal details\s+are masked before it is saved/)).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("shows the report as plain text, with the text it belongs to and the full report link", async () => {
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  answerWith();
  const { container } = render(<Panel />);
  expect(await screen.findByText("High risk")).toBeTruthy();
  expect(screen.getByLabelText("Selected text").textContent).toBe(OFFER);
  expect(screen.getByText("<img src=x onerror=alert(1)>")).toBeTruthy();
  expect(container.querySelector("img")).toBeNull();
  expect(screen.getByRole("link", { name: "Full report" }).getAttribute("href")).toBe(
    `http://localhost:3000/report/${ID}`,
  );
});

test("if the text was lost, it asks to select it again instead of loading forever", async () => {
  render(<Panel />);
  await screen.findByText(/Select the text again/);
  await click("a");
  expect((await screen.findByRole("alert")).textContent).toContain("Select the text again");
  expect(screen.queryByRole("status")).toBeNull();
});

test("if the background script never answers, it stops waiting", async () => {
  render(<Panel />);
  await screen.findByText(/Select the text again/);
  vi.useFakeTimers();
  takeText.mockReturnValue(new Promise(() => {}));
  await click("a");
  expect(screen.getByRole("status").textContent).toContain("Reading");
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  expect(screen.getByRole("alert").textContent).toContain("Select the text again");
});

test("ignores clicks in other windows and clicks it already handled", async () => {
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  answerWith();
  render(<Panel />);
  await screen.findByText("High risk");
  await click("a");
  await click("b", 2);
  expect(screen.getByText("High risk")).toBeTruthy();
  expect(takeText).toHaveBeenCalledTimes(1);
});

test("new text replaces the old result", async () => {
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  answerWith();
  render(<Panel />);
  await screen.findByText("High risk");
  answerWith(makeCheck({ report: makeReport({ level: "low", level_label: "Low risk" }) }));
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OTHER_OFFER }, clickId: "b" });
  await click("b");
  expect(await screen.findByText("Low risk")).toBeTruthy();
  expect(screen.queryByText("High risk")).toBeNull();
  expect(screen.getByLabelText("Selected text").textContent).toBe(OTHER_OFFER);
});

test("rate limited: shows the API's message and keeps the button off until Retry-After", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  fetchMock.mockResolvedValueOnce(
    json({ error: { message: "HireSafe has reached its daily limit for everyone." } }, 429, {
      "Retry-After": "120",
    }),
  );
  render(<Panel />);
  expect(await screen.findByText(/daily limit for everyone/)).toBeTruthy();
  expect(screen.getByText(/in about 2 minutes/)).toBeTruthy();
  const button = screen.getByRole<HTMLButtonElement>("button", { name: "Try again" });
  expect(button.disabled).toBe(true);
  await act(() => vi.advanceTimersByTimeAsync(121_000));
  expect(button.disabled).toBe(false);
});

test("deletes only after a second click", async () => {
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  answerWith();
  const user = userEvent.setup();
  render(<Panel />);
  await user.click(await screen.findByRole("button", { name: "Delete this check" }));
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
  await user.click(screen.getByRole("button", { name: "Yes, delete" }));
  expect(await screen.findByText(/were deleted/)).toBeTruthy();
  expect(screen.queryByRole("link", { name: "Full report" })).toBeNull();
});

test("first use: shows the whole text and the notice, and sends only after accepting", async () => {
  window.localStorage.clear();
  const long = `${OFFER} ${"More details. ".repeat(40)}The end.`;
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: long }, clickId: "a" });
  answerWith();
  const user = userEvent.setup();
  render(<Panel />);
  expect((await screen.findByRole("region", { name: "Text to check" })).textContent).toBe(long);
  expect(screen.getByText(/will be sent to HireSafe/)).toBeTruthy();
  expect(screen.getByText(/masked before it is saved/)).toBeTruthy();
  expect(screen.getByText(/deleted after 30 days/)).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Check this text" }));
  expect(await screen.findByText("High risk")).toBeTruthy();
});

test("first use: Cancel says that nothing was sent", async () => {
  window.localStorage.clear();
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  const user = userEvent.setup();
  render(<Panel />);
  await user.click(await screen.findByRole("button", { name: "Cancel" }));
  expect(screen.getByRole("status").textContent).toContain("Nothing was sent");
  expect(screen.queryByText(OFFER)).toBeNull();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("the excerpt is joined into normal text, but the text is sent unchanged", async () => {
  const menu = `Home\nNews\n\nSport\n${OFFER}`;
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: menu }, clickId: "a" });
  answerWith();
  render(<Panel />);
  await screen.findByText("High risk");
  expect(screen.getByLabelText("Selected text").textContent).toBe(`Home News Sport ${OFFER}`);
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(post![1]?.body as string)).toEqual({ text: menu });
});

test("announces the result in a region that was there before, and brings it into sight", async () => {
  answerWith();
  const { container } = render(<Panel />);
  await screen.findByText(/Select the text again/);
  const region = container.querySelector("[aria-live=polite]")!;
  expect(region.textContent).toBe("");
  takeText.mockResolvedValueOnce({ choice: { what: "selection", text: OFFER }, clickId: "a" });
  await click("a");
  const badge = await screen.findByText("High risk");
  expect(container.querySelector("[aria-live=polite]")).toBe(region);
  expect(region.textContent).toBe(
    "Result: High risk. High risk: asks you to pay Rs 2,999 before joining.",
  );
  const { mock } = vi.mocked(Element.prototype.scrollIntoView);
  expect(mock.contexts).toEqual([badge]);
});
