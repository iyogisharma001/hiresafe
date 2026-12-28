import { beforeEach, expect, test, vi } from "vitest";
import { browser } from "wxt/browser";
import { isStillOpen, readPage, type Page } from "./page";
import { MAX_PAGE_CHARS } from "./page-text";

const executeScript = vi.fn();
const get = vi.fn();
const URL_ = "https://offer.example/a";
const page: Page = { tabId: 7, documentId: "d1", url: URL_, text: "offer" };

beforeEach(() => {
  executeScript.mockReset();
  get.mockReset().mockResolvedValue({ active: true });
  Object.assign(browser, { scripting: { executeScript }, tabs: { get } });
});

test("returns the text with the exact page it came from", async () => {
  executeScript.mockResolvedValue([{ documentId: "d1", result: { url: URL_, text: "offer" } }]);
  expect(await readPage(7)).toEqual(page);
});

test.each([
  ["Cannot access contents of the page. Extension manifest must request permission.", "blocked"],
  ['Cannot access contents of url "https://a.example/".', "blocked"],
  ["Cannot access a chrome:// URL", "forbidden"],
  ["The extensions gallery cannot be scripted.", "forbidden"],
  ["Frame with ID 0 is showing error page", "forbidden"],
])("%s -> %s", async (message, problem) => {
  executeScript.mockRejectedValue(new Error(message));
  expect(await readPage(7)).toBe(problem);
});

test.each([
  ["", "empty"],
  ["x".repeat(MAX_PAGE_CHARS + 1), "too-long"],
])("empty and huge pages get their own message", async (text, problem) => {
  executeScript.mockResolvedValue([{ documentId: "d1", result: { url: URL_, text } }]);
  expect(await readPage(7)).toBe(problem);
});

test("a page that never answers doesn't keep the student waiting", async () => {
  vi.useFakeTimers();
  executeScript.mockReturnValue(new Promise(() => {}));
  const result = readPage(7);
  await vi.advanceTimersByTimeAsync(5_000);
  expect(await result).toBe("no-answer");
});

test("still open: same tab in front, same document and same address", async () => {
  executeScript.mockResolvedValue([{ documentId: "d1", result: URL_ }]);
  expect(await isStillOpen(page)).toBe(true);
  executeScript.mockResolvedValue([{ documentId: "d2", result: URL_ }]);
  expect(await isStillOpen(page)).toBe(false);
  executeScript.mockResolvedValue([{ documentId: "d1", result: `${URL_}#other-mail` }]);
  expect(await isStillOpen(page)).toBe(false);
});

test("not still open: another tab is in front, or we can't tell", async () => {
  executeScript.mockResolvedValue([{ documentId: "d1", result: URL_ }]);
  get.mockResolvedValue({ active: false });
  expect(await isStillOpen(page)).toBe(false);
  get.mockResolvedValue({ active: true });
  executeScript.mockRejectedValue(new Error("Cannot access contents of the page."));
  expect(await isStillOpen(page)).toBe(false);
});
