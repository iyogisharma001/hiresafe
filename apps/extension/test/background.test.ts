import { beforeEach, expect, test, vi } from "vitest";
import { browser } from "wxt/browser";
import background, { PAGE_MENU, SELECTION_MENU } from "../entrypoints/background";

type Listener = (...args: unknown[]) => unknown;
const PANEL = "chrome-extension://hiresafe/sidepanel.html";
const calls: string[] = [];
let clicked: Listener;
let iconClicked: Listener;
let installed: Listener;
let messaged: Listener;

const event = (save: (l: Listener) => void) => ({ addListener: save });
const contextMenus = {
  onClicked: event((l) => (clicked = l)),
  removeAll: vi.fn(async () => {}),
  create: vi.fn(),
};
const sendMessage = vi.fn(async () => {});

beforeEach(() => {
  calls.length = 0;
  Object.assign(browser, {
    contextMenus,
    action: { onClicked: event((l) => (iconClicked = l)) },
    sidePanel: { open: vi.fn(async () => void calls.push("open")) },
    scripting: {
      executeScript: vi.fn(async () => {
        calls.push("read");
        return [{ result: "Pay a fee\nof Rs 500" }];
      }),
    },
    runtime: {
      id: "hiresafe",
      getURL: () => PANEL,
      sendMessage,
      onInstalled: event((l) => (installed = l)),
      onMessage: event((l) => (messaged = l)),
    },
  });
  background.main();
});

const click = () =>
  clicked({ menuItemId: SELECTION_MENU, frameId: 0, selectionText: "x" }, { id: 7, windowId: 1 });

function ask(sender: object) {
  return new Promise((resolve) => {
    const answering = messaged({ type: "take-text", windowId: 1 }, sender, resolve);
    if (!answering) resolve("refused");
  });
}

test("adds one menu item for selected text and one for pages", async () => {
  await installed();
  expect(contextMenus.removeAll).toHaveBeenCalled();
  expect(contextMenus.create).toHaveBeenCalledWith({
    id: SELECTION_MENU,
    title: "Check with HireSafe",
    contexts: ["selection"],
  });
  expect(contextMenus.create).toHaveBeenCalledWith(
    expect.objectContaining({
      id: PAGE_MENU,
      title: "Check this page with HireSafe",
      contexts: ["page"],
    }),
  );
});

test("a click opens the panel first, then hands the text over once", async () => {
  click();
  expect(calls).toEqual(["open", "read"]);
  const sender = { id: "hiresafe", url: PANEL };
  expect(await ask(sender)).toMatchObject({
    choice: { what: "selection", text: "Pay a fee\nof Rs 500" },
  });
  expect(await ask(sender)).toBeNull();
});

test("the message to the open panel doesn't contain the text", () => {
  click();
  expect(JSON.stringify(sendMessage.mock.calls)).not.toContain("fee");
});

test("pages and other extensions can't get the text", async () => {
  click();
  expect(await ask({ id: "hiresafe", url: "https://evil.example/" })).toBe("refused");
  expect(await ask({ id: "other", url: PANEL })).toBe("refused");
});

test("after Chrome restarts the background script, the text is gone and it says so", async () => {
  click();
  background.main();
  expect(await ask({ id: "hiresafe", url: PANEL })).toBeNull();
});

test("the page menu item opens the panel and says which tab, without reading the page", async () => {
  clicked({ menuItemId: PAGE_MENU, frameId: 0 }, { id: 7, windowId: 1 });
  expect(calls).toEqual(["open"]);
  expect(await ask({ id: "hiresafe", url: PANEL })).toMatchObject({ choice: { what: "page", tabId: 7 } });
});

test("the toolbar icon only opens the panel", async () => {
  iconClicked({ id: 7, windowId: 1 });
  expect(calls).toEqual(["open"]);
  expect(await ask({ id: "hiresafe", url: PANEL })).toBeNull();
});
