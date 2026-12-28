import { browser, type Browser } from "wxt/browser";
import { defineBackground } from "wxt/utils/define-background";
import { isTakeText, type TextReady } from "../lib/messages";
import { PendingText } from "../lib/pending";
import { readSelection } from "../lib/selection";

export const MENU_ID = "check-selection";

// Listeners are added right away, because Chrome restarts this script for each event.
export default defineBackground(() => {
  const pending = new PendingText();

  browser.runtime.onInstalled.addListener(async () => {
    // An update runs this again, and adding the same item twice is an error.
    await browser.contextMenus.removeAll();
    browser.contextMenus.create({
      id: MENU_ID,
      title: "Check with HireSafe",
      contexts: ["selection"],
    });
  });

  browser.contextMenus.onClicked.addListener((info, tab) => {
    if (info.menuItemId !== MENU_ID || tab?.id === undefined) return;
    const { id: tabId, windowId } = tab;
    // Must come first, with nothing awaited before it: Chrome allows it only during the click.
    browser.sidePanel.open({ windowId }).catch(() => {
      // The panel can still be opened from Chrome's side panel menu.
    });
    const clickId = crypto.randomUUID();
    pending.put(windowId, clickId, readSelection(tabId, info.frameId ?? 0, info.selectionText ?? ""));
    // For a panel that is already open. One that is still opening asks for the text by itself.
    const message: TextReady = { type: "text-ready", windowId, clickId };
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
