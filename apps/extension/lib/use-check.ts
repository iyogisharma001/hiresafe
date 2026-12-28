import { useEffect, useRef, useState } from "react";
import { browser } from "wxt/browser";
import { isTextReady, takeText } from "./messages";
import { activeTabId } from "./page";
import { CheckSession, type View } from "./session";

/** Connects the panel to the background script and to one check session. */
export function useCheck() {
  const [view, setView] = useState<View>({ kind: "idle" });
  const sessionRef = useRef<CheckSession | null>(null);

  useEffect(() => {
    const session = new CheckSession(setView);
    sessionRef.current = session;
    const thisWindow = browser.windows.getCurrent().then((w) => w.id ?? -1);
    let closed = false;
    let lastClick: string | null = null;

    // clickId is null when the panel has just opened and doesn't know of a click.
    async function receive(clickId: string | null) {
      const taken = await takeText(await thisWindow);
      if (closed) return;
      if (taken) {
        lastClick = taken.clickId;
        if (taken.choice.what === "page") void session.checkPage(taken.choice.tabId);
        else void session.start(taken.choice.text);
      } else if (clickId && clickId !== lastClick) {
        session.lost();
      }
    }

    async function onMessage(message: unknown) {
      if (!isTextReady(message) || message.windowId !== (await thisWindow)) return;
      // While opening, the panel may already have fetched this text by itself.
      if (closed || message.clickId === lastClick) return;
      session.reading(message.what);
      await receive(message.clickId);
    }

    const onActivated = () => void session.tabChanged();
    const onUpdated = (_tabId: number, change: { status?: string; url?: string }) => {
      if (change.status || change.url) void session.tabChanged();
    };
    browser.tabs.onActivated.addListener(onActivated);
    browser.tabs.onUpdated.addListener(onUpdated);
    const listener = (message: unknown) => void onMessage(message);
    browser.runtime.onMessage.addListener(listener);
    void receive(null);
    return () => {
      closed = true;
      browser.tabs.onActivated.removeListener(onActivated);
      browser.tabs.onUpdated.removeListener(onUpdated);
      browser.runtime.onMessage.removeListener(listener);
      session.close();
    };
  }, []);

  return {
    view,
    checkPage: async () => {
      const { id } = await browser.windows.getCurrent();
      await sessionRef.current?.checkPage(await activeTabId(id ?? -1));
    },
    confirmPage: (text: string) => void sessionRef.current?.confirmPage(text),
    accept: () => void sessionRef.current?.accept(),
    cancel: () => sessionRef.current?.cancel(),
    retry: () => void sessionRef.current?.retry(),
    remove: () => void sessionRef.current?.delete(),
  };
}
