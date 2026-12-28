// Checking a whole page: preview, confirm, and moving to another page.
import { beforeEach, expect, test, vi } from "vitest";
import { OFFER, OTHER_OFFER, created, json, makeCheck } from "../test/fixtures";
import { hasAcceptedNotice } from "./consent";
import { isStillOpen, readPage, type Page } from "./page";
import { CheckSession, MAX_CHARS, type View } from "./session";

vi.mock("./page", async (original) => ({
  ...(await original<typeof import("./page")>()),
  readPage: vi.fn(),
  isStillOpen: vi.fn(),
}));

const page: Page = { tabId: 7, documentId: "d1", url: "https://offer.example/a", text: OFFER };
const fetchMock = vi.fn<typeof fetch>();
let views: View[];
let session: CheckSession;
const last = () => views[views.length - 1]!;

beforeEach(() => {
  fetchMock.mockReset().mockImplementation(async (_url, init) =>
    init?.method === "POST" ? created() : json(makeCheck()),
  );
  vi.stubGlobal("fetch", fetchMock);
  vi.mocked(readPage).mockReset().mockResolvedValue(page);
  vi.mocked(isStillOpen).mockReset().mockResolvedValue(true);
  views = [];
  session = new CheckSession((view) => views.push(view));
});

test("shows a preview and sends nothing", async () => {
  await session.checkPage(7);
  expect(last()).toEqual({ kind: "preview", text: OFFER, host: "offer.example" });
  expect(fetchMock).not.toHaveBeenCalled();
});

test("sends the edited text once, and only after confirming", async () => {
  await session.checkPage(7);
  await Promise.all([session.confirmPage(OTHER_OFFER), session.confirmPage(OTHER_OFFER)]);
  expect(last()).toMatchObject({
    kind: "result",
    text: OTHER_OFFER,
    from: { host: "offer.example", moved: false },
  });
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts.map(([, init]) => JSON.parse(init?.body as string))).toEqual([{ text: OTHER_OFFER }]);
});

test("a page preview doesn't count as accepting the notice for selected text", async () => {
  await session.checkPage(7);
  await session.confirmPage(OFFER);
  expect(hasAcceptedNotice()).toBe(false);
});

test("cancel forgets the text", async () => {
  await session.checkPage(7);
  session.cancel();
  await session.confirmPage(OFFER);
  expect(last()).toEqual({ kind: "cancelled" });
  expect(fetchMock).not.toHaveBeenCalled();
});

test("text over the limit is never sent", async () => {
  await session.checkPage(7);
  await session.confirmPage("x".repeat(MAX_CHARS + 1));
  expect(last().kind).toBe("problem");
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a page that can't be read shows why", async () => {
  vi.mocked(readPage).mockResolvedValue("blocked");
  await session.checkPage(7);
  expect(last()).toEqual({
    kind: "page-problem",
    problem: "blocked",
    message: "Click the HireSafe icon in Chrome's toolbar, then try again.",
  });
});

test("moving to another page removes the preview", async () => {
  await session.checkPage(7);
  vi.mocked(isStillOpen).mockResolvedValue(false);
  await session.tabChanged();
  expect(last()).toEqual({ kind: "page-changed" });
  await session.confirmPage(OFFER);
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a tab event on the same page keeps the preview", async () => {
  await session.checkPage(7);
  const before = views.length;
  await session.tabChanged();
  expect(views.length).toBe(before);
});

test("confirming checks the page again, even if Chrome reported no change", async () => {
  await session.checkPage(7);
  vi.mocked(isStillOpen).mockResolvedValue(false);
  await session.confirmPage(OFFER);
  expect(last()).toEqual({ kind: "page-changed" });
  expect(fetchMock).not.toHaveBeenCalled();
});

test("moving while the page is being read never shows the old text", async () => {
  vi.mocked(isStillOpen).mockImplementationOnce(async () => {
    await session.tabChanged();
    return true;
  });
  vi.mocked(isStillOpen).mockResolvedValue(false);
  await session.checkPage(7);
  expect(last()).toEqual({ kind: "page-changed" });
  expect(views.some((view) => view.kind === "preview")).toBe(false);
});

test("moving after the check marks the result as the earlier page's", async () => {
  await session.checkPage(7);
  await session.confirmPage(OFFER);
  vi.mocked(isStillOpen).mockResolvedValue(false);
  await session.tabChanged();
  expect(last()).toMatchObject({ kind: "result", from: { moved: true } });
  // Checking the new page starts clean.
  vi.mocked(isStillOpen).mockResolvedValue(true);
  await session.checkPage(8);
  await session.confirmPage(OTHER_OFFER);
  expect(last()).toMatchObject({ kind: "result", text: OTHER_OFFER, from: { moved: false } });
});

async function movedAway() {
  await session.checkPage(7);
  await session.confirmPage(OFFER);
  vi.mocked(isStillOpen).mockResolvedValue(false);
  await session.tabChanged();
  expect(last()).toMatchObject({ kind: "result", from: { moved: true } });
}

test("coming back to the same page removes the note", async () => {
  await movedAway();
  vi.mocked(isStillOpen).mockResolvedValue(true);
  await session.tabChanged();
  expect(last()).toMatchObject({ kind: "result", text: OFFER, from: { moved: false } });
});

test("coming back to a reloaded page keeps the note", async () => {
  await movedAway();
  // isStillOpen also says no for a reloaded page; page.test.ts covers that.
  await session.tabChanged();
  expect(last()).toMatchObject({ kind: "result", from: { moved: true } });
});

test("after quick tab switches, only the newest answer counts", async () => {
  await movedAway();
  let answerOld: (open: boolean) => void = () => {};
  vi.mocked(isStillOpen).mockReturnValueOnce(new Promise((resolve) => (answerOld = resolve)));
  const older = session.tabChanged();
  vi.mocked(isStillOpen).mockResolvedValue(true);
  await session.tabChanged();
  answerOld(false);
  await older;
  expect(last()).toMatchObject({ kind: "result", from: { moved: false } });
});
