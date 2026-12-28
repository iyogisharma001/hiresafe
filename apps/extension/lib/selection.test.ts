import { afterEach, expect, test, vi } from "vitest";
import { browser } from "wxt/browser";
import { readSelection, selectedTextInPage } from "./selection";

function stubScript(run: () => Promise<unknown>) {
  const executeScript = vi.fn(run);
  Object.assign(browser, { scripting: { executeScript } });
  return executeScript;
}

afterEach(() => {
  document.body.innerHTML = "";
});

test("keeps the line breaks of the page's own selection", async () => {
  const script = stubScript(async () => [{ result: "Bond:\n2 years" }]);
  expect(await readSelection(7, 3, "Bond: 2 years")).toBe("Bond:\n2 years");
  expect(script.mock.calls[0]).toEqual([
    { target: { tabId: 7, frameIds: [3] }, func: selectedTextInPage },
  ]);
});

test("uses Chrome's text when the page can't be read", async () => {
  stubScript(async () => {
    throw new Error("Cannot access contents of the page");
  });
  expect(await readSelection(7, 0, "from Chrome")).toBe("from Chrome");
});

test("uses Chrome's text when the page returns nothing", async () => {
  stubScript(async () => [{ result: "" }]);
  expect(await readSelection(7, 0, "from Chrome")).toBe("from Chrome");
});

test("uses Chrome's text when the page never answers", async () => {
  vi.useFakeTimers();
  stubScript(() => new Promise(() => {}));
  const text = readSelection(7, 0, "from Chrome");
  await vi.advanceTimersByTimeAsync(2_000);
  expect(await text).toBe("from Chrome");
});

test("reads only the selected part of a text box, and never a password box", () => {
  document.body.innerHTML = "<textarea>one two three</textarea><input type=password value=secret>";
  const box = document.querySelector("textarea")!;
  box.focus();
  box.setSelectionRange(4, 7);
  expect(selectedTextInPage()).toBe("two");

  const password = document.querySelector("input")!;
  password.focus();
  password.select();
  expect(selectedTextInPage()).not.toContain("secret");
});
