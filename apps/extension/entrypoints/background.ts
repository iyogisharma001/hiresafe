import { browser, type Browser } from "wxt/browser";
import { defineBackground } from "wxt/utils/define-background";
import { isTakeText, type Choice, type TextReady } from "../lib/messages";
import { PendingText } from "../lib/pending";
import { readSelection } from "../lib/selection";

export const SELECTION_MENU = "check-selection";
export const PAGE_MENU = "check-page";

// Listeners are added right away, because Chrome restarts this script for each event.
export default defineBackground(() => {
  const pending = new PendingText();

  function openPanel(windowId: number): void {
    browser.sidePanel.open({ windowId }).catch(() => {
      // The panel can still be opened from Chrome's side panel menu.
    });
  }

  // Also gives access to this page (activeTab), so "Check this page" in the panel can read it.
  // Chrome's own "icon opens the panel" setting doesn't give that access. Nothing is read here.
  browser.action.onClicked.addListener((tab) => openPanel(tab.windowId));

  browser.runtime.onInstalled.addListener(async () => {
    // An update runs this again, and adding the same item twice is an error.
    await browser.contextMenus.removeAll();
    browser.contextMenus.create({
      id: SELECTION_MENU,
      title: "Check with HireSafe",
      contexts: ["selection"],
    });
    browser.contextMenus.create({
      id: PAGE_MENU,
      title: "Check this page with HireSafe",
      contexts: ["page"],
      // Where the item is shown. This doesn't give access to these pages.
      documentUrlPatterns: ["http://*/*", "https://*/*"],
    });
  });

  browser.contextMenus.onClicked.addListener((info, tab) => {
    const what = info.menuItemId === PAGE_MENU ? "page" : "selection";
    if (tab?.id === undefined) return;
    const { id: tabId, windowId } = tab;
    // Must come first, with nothing awaited before it: Chrome allows it only during the click.
    openPanel(windowId);
    const clickId = crypto.randomUUID();
    const choice: Promise<Choice> =
      what === "page"
        ? Promise.resolve({ what, tabId })
        : readSelection(tabId, info.frameId ?? 0, info.selectionText ?? "").then((text) => ({
            what,
            text,
          }));
    pending.put(windowId, clickId, choice);
    // For a panel that is already open. One that is still opening asks for the text by itself.
    const message: TextReady = { type: "text-ready", windowId, clickId, what };
    browser.runtime.sendMessage(message).catch(() => {});
  });

  browser.runtime.onMessage.addListener(
    (message: unknown, sender: Browser.runtime.MessageSender, sendResponse) => {
      // Only our own side panel may have the text.
      const panel = browser.runtime.getURL("/sidepanel.html");
      if (!isTakeText(message) || sender.id !== browser.runtime.id || sender.url !== panel) return;
      void pending.take(message.windowId).then(sendResponse);
      // Keeps the channel open until sendResponse is called.
      return true;
    },
  );
});
