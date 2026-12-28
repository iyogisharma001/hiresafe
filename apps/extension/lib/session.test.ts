import { beforeEach, expect, test, vi } from "vitest";
import { ID, OFFER, OTHER_OFFER, created, json, makeCheck, makeReport } from "../test/fixtures";
import { NOTICE_KEY, hasAcceptedNotice, rememberNoticeAccepted } from "./consent";
import { CheckSession, MAX_CHARS, type View } from "./session";
import { POLL_GIVE_UP_MS } from "./shared";

const fetchMock = vi.fn<typeof fetch>();
let views: View[];
let session: CheckSession;
const last = () => views[views.length - 1]!;
const problem = () => last() as Extract<View, { kind: "problem" }>;
const posts = () => fetchMock.mock.calls.filter(([, init]) => init?.method === "POST").length;

beforeEach(() => {
  vi.useFakeTimers();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  views = [];
  rememberNoticeAccepted();
  session = new CheckSession((view) => views.push(view));
});

test("sends the text, waits and shows the report", async () => {
  fetchMock
    .mockResolvedValueOnce(created())
    .mockResolvedValueOnce(json(makeCheck({ status: "running", report: null })))
    .mockResolvedValueOnce(json(makeCheck()));
  const run = session.start(`  ${OFFER}\n`);
  await vi.runAllTimersAsync();
  await run;
  expect(views[0]!.kind).toBe("loading");
  expect(last()).toMatchObject({ kind: "result", id: ID, text: OFFER });
  const [url, init] = fetchMock.mock.calls[0]!;
  expect(url).toBe("http://localhost:8000/v1/checks");
  expect(JSON.parse(init?.body as string)).toEqual({ text: OFFER });
});

test.each([
  ["too short", "Hi, you got the job"],
  ["too long", "x".repeat(MAX_CHARS + 1)],
])("text that is %s is not sent", async (words, text) => {
  await session.start(text);
  expect(problem().message).toContain(words);
  expect(problem().canRetry).toBe(false);
  expect(fetchMock).not.toHaveBeenCalled();
});

test("length is counted like the API: an emoji is one character", async () => {
  await session.start("😀".repeat(19));
  expect(problem().message).toContain("too short");
  fetchMock.mockImplementation(async (_url, init) => (init?.method === "POST" ? created() : json(makeCheck())));
  await session.start("😀".repeat(MAX_CHARS));
  expect(last().kind).toBe("result");
});

test.each([
  "Too many checks from your internet connection (the limit is 20 an hour). You can try again after 4:36 PM.",
  "Too many checks from your internet connection (the limit is 60 a day). You can try again after 4:36 PM.",
  "HireSafe has reached its daily limit for everyone. You can try again after 4:36 PM.",
])("a 429 shows the API's own words and its Retry-After: %s", async (message) => {
  vi.setSystemTime(1_000_000);
  fetchMock.mockResolvedValueOnce(
    json({ error: { code: "rate_limited", message } }, 429, { "Retry-After": "90" }),
  );
  await session.start(OFFER);
  expect(problem()).toMatchObject({ message, canRetry: true, retryAt: 1_090_000 });
  expect(posts()).toBe(1);
});

test("a 429 while waiting keeps the check, so trying again doesn't send the text again", async () => {
  fetchMock
    .mockResolvedValueOnce(created())
    .mockResolvedValueOnce(json({ error: { message: "Slow down." } }, 429, { "Retry-After": "5" }))
    .mockResolvedValueOnce(json(makeCheck()));
  await session.start(OFFER);
  expect(problem()).toMatchObject({ message: "Slow down.", canRetry: true });
  await session.retry();
  expect(last().kind).toBe("result");
  expect(posts()).toBe(1);
});

test("offline: nothing is resent until the student asks", async () => {
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  await session.start(OFFER);
  await vi.runAllTimersAsync();
  expect(problem().message).toContain("couldn't reach HireSafe");
  expect(posts()).toBe(1);

  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.retry();
  expect(last().kind).toBe("result");
  expect(posts()).toBe(2);
});

test("a short network drop while waiting recovers by itself", async () => {
  fetchMock
    .mockResolvedValueOnce(created())
    .mockRejectedValueOnce(new TypeError("Failed to fetch"))
    .mockResolvedValueOnce(json(makeCheck()));
  const run = session.start(OFFER);
  await vi.runAllTimersAsync();
  await run;
  expect(views.some((v) => v.kind === "loading" && v.message.includes("Trying again"))).toBe(true);
  expect(last().kind).toBe("result");
});

test("waiting stops after the time limit, and trying again asks for the same check", async () => {
  fetchMock.mockImplementation(async (_url, init) =>
    init?.method === "POST" ? created() : json(makeCheck({ status: "queued", report: null })),
  );
  const run = session.start(OFFER);
  await vi.advanceTimersByTimeAsync(POLL_GIVE_UP_MS);
  await run;
  expect(problem().message).toContain("longer than expected");
  const calls = fetchMock.mock.calls.length;
  await vi.advanceTimersByTimeAsync(POLL_GIVE_UP_MS);
  expect(fetchMock.mock.calls.length).toBe(calls);

  fetchMock.mockImplementation(async () => json(makeCheck()));
  await session.retry();
  expect(last().kind).toBe("result");
  expect(posts()).toBe(1);
});

test("an old result never appears under new text, even if it arrives last", async () => {
  let answerOld: (response: Response) => void = () => {};
  fetchMock
    .mockResolvedValueOnce(created("old"))
    .mockReturnValueOnce(new Promise((resolve) => (answerOld = resolve)));
  const oldRun = session.start(OFFER);
  await vi.advanceTimersByTimeAsync(0);

  const newReport = makeReport({ summary: "New summary" });
  fetchMock
    .mockResolvedValueOnce(created("new"))
    .mockResolvedValueOnce(json(makeCheck({ id: "new", report: newReport })));
  await session.start(OTHER_OFFER);
  const viewsBefore = views.length;

  answerOld(json(makeCheck({ id: "old" })));
  await oldRun;
  expect(views.length).toBe(viewsBefore);
  expect(last()).toMatchObject({ kind: "result", id: "new", text: OTHER_OFFER, report: newReport });
});

test("if the old text was still being sent, its answer is ignored too", async () => {
  let answerOld: (response: Response) => void = () => {};
  fetchMock.mockReturnValueOnce(new Promise((resolve) => (answerOld = resolve)));
  const oldRun = session.start(OFFER);
  fetchMock.mockResolvedValueOnce(created("new")).mockResolvedValueOnce(json(makeCheck({ id: "new" })));
  await session.start(OTHER_OFFER);
  answerOld(created("old"));
  await oldRun;
  expect(last()).toMatchObject({ kind: "result", id: "new", text: OTHER_OFFER });
  expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/old"))).toBe(false);
});

test("a failed check offers to send the text again", async () => {
  fetchMock
    .mockResolvedValueOnce(created())
    .mockResolvedValueOnce(json(makeCheck({ status: "failed", report: null })));
  await session.start(OFFER);
  expect(problem()).toMatchObject({ kind: "problem", canRetry: true });
  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.retry();
  expect(posts()).toBe(2);
});

async function finishedCheck() {
  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.start(OFFER);
  return last() as Extract<View, { kind: "result" }>;
}

test("deleting uses the key from this check", async () => {
  const view = await finishedCheck();
  fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
  await session.delete(view);
  expect(last().kind).toBe("deleted");
  const [url, init] = fetchMock.mock.calls[2]!;
  expect(url).toBe(`http://localhost:8000/v1/checks/${ID}`);
  expect(init).toMatchObject({ method: "DELETE", headers: { "X-Deletion-Token": `token-${ID}` } });
});

test("if deleting fails, the report stays and the reason is shown", async () => {
  const view = await finishedCheck();
  fetchMock.mockResolvedValueOnce(json({ error: { message: "Too many requests." } }, 429));
  await session.delete(view);
  expect(last()).toMatchObject({ kind: "result", deleting: false, deleteError: "Too many requests." });
});

test("first use: nothing is sent, however long the student waits", async () => {
  window.localStorage.clear();
  await session.start(OFFER);
  await vi.advanceTimersByTimeAsync(POLL_GIVE_UP_MS);
  expect(last()).toEqual({ kind: "first-use", text: OFFER });
  expect(fetchMock).not.toHaveBeenCalled();
});

test("cancel sends nothing and shows the notice again next time", async () => {
  window.localStorage.clear();
  await session.start(OFFER);
  session.cancel();
  expect(last()).toEqual({ kind: "cancelled" });
  await session.accept();
  await session.start(OTHER_OFFER);
  expect(last()).toEqual({ kind: "first-use", text: OTHER_OFFER });
  expect(fetchMock).not.toHaveBeenCalled();
});

test("accept sends the text once, and later checks start straight away", async () => {
  window.localStorage.clear();
  fetchMock.mockImplementation(async (_url, init) =>
    init?.method === "POST" ? created() : json(makeCheck()),
  );
  await session.start(OFFER);
  await Promise.all([session.accept(), session.accept()]);
  expect(last()).toMatchObject({ kind: "result", text: OFFER });
  expect(posts()).toBe(1);

  // A new session, as when the panel is closed and opened again.
  const later = new CheckSession((view) => views.push(view));
  views = [];
  await later.start(OTHER_OFFER);
  expect(views.some((view) => view.kind === "first-use")).toBe(false);
  expect(last()).toMatchObject({ kind: "result", text: OTHER_OFFER });
  expect(posts()).toBe(2);
});

test("only the acceptance is stored, never the text", async () => {
  window.localStorage.clear();
  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.start(OFFER);
  await session.accept();
  expect(Object.entries(window.localStorage)).toEqual([[NOTICE_KEY, "1"]]);
});

test("newer text during the notice replaces the older text", async () => {
  window.localStorage.clear();
  await session.start(OFFER);
  await session.start(OTHER_OFFER);
  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.accept();
  expect(JSON.parse(fetchMock.mock.calls[0]![1]?.body as string)).toEqual({ text: OTHER_OFFER });
  expect(posts()).toBe(1);
});

test("if localStorage is blocked, the notice is shown every time", async () => {
  vi.stubGlobal("localStorage", {
    getItem: () => { throw new Error("blocked"); },
    setItem: () => { throw new Error("blocked"); },
    clear: () => {},
  });
  expect(hasAcceptedNotice()).toBe(false);
  await session.start(OFFER);
  expect(last().kind).toBe("first-use");
  expect(fetchMock).not.toHaveBeenCalled();

  fetchMock.mockResolvedValueOnce(created()).mockResolvedValueOnce(json(makeCheck()));
  await session.accept();
  expect(last().kind).toBe("result");
  await session.start(OTHER_OFFER);
  expect(last().kind).toBe("first-use");
  expect(posts()).toBe(1);
});
