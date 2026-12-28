// Reads the page in one tab, only after the student asked for it.
import { browser } from "wxt/browser";
import { MAX_PAGE_CHARS, visibleTextInPage } from "./page-text";

const READ_TIMEOUT_MS = 5_000;

/** The text of one page, tied to the exact page it came from. */
export type Page = { tabId: number; documentId: string; url: string; text: string };
export type PageProblem = "blocked" | "forbidden" | "empty" | "too-long" | "no-answer";

export const PAGE_MESSAGES: Record<PageProblem, string> = {
  blocked: "Click the HireSafe icon in Chrome's toolbar, then try again.",
  forbidden:
    "Chrome doesn't let extensions read this page. Open the offer on a normal website and try again.",
  empty:
    "We found no text to read on this page. We don't read pictures, form fields, PDFs or embedded " +
    "frames. If you can select the text, select it, right-click it and choose Check with HireSafe.",
  "too-long":
    "This page has too much text to show here. Select only the offer, right-click it and choose " +
    "Check with HireSafe.",
  "no-answer": "The page didn't answer. Wait until it has finished loading, then try again.",
};

function within<T>(work: Promise<T>): Promise<T | null> {
  const silence = new Promise<null>((resolve) => setTimeout(() => resolve(null), READ_TIMEOUT_MS));
  return Promise.race([work, silence]);
}

/** The tab the student is looking at in this window. */
export async function activeTabId(windowId: number): Promise<number | null> {
  const [tab] = await browser.tabs.query({ active: true, windowId });
  return tab?.id ?? null;
}

export async function readPage(tabId: number | null): Promise<Page | PageProblem> {
  if (tabId === null) return "blocked";
  try {
    const results = await within(
      browser.scripting.executeScript({
        target: { tabId },
        func: visibleTextInPage,
        args: [MAX_PAGE_CHARS],
      }),
    );
    if (results === null) return "no-answer";
    const found = results[0];
    if (!found?.result?.text) return "empty";
    const { text, url } = found.result;
    if (text.length > MAX_PAGE_CHARS) return "too-long";
    return { tabId, documentId: found.documentId, url, text };
  } catch (err) {
    // Pages no click can unlock: Chrome's own pages, the Web Store, error pages, company policy.
    const reason = err instanceof Error ? err.message : "";
    const never = /chrome[\w-]*:\/\/|gallery|cannot be scripted|policy|error page/i;
    return never.test(reason) ? "forbidden" : "blocked";
  }
}

/** Is the student still looking at this exact page? If we can't tell, the answer is no. */
export async function isStillOpen(page: Page): Promise<boolean> {
  try {
    const tab = await browser.tabs.get(page.tabId);
    if (!tab.active) return false;
    const results = await within(
      browser.scripting.executeScript({
        target: { tabId: page.tabId },
        func: () => location.href,
        injectImmediately: true,
      }),
    );
    // The address also changes when a site such as Gmail swaps its content without a page load.
    return results?.[0]?.documentId === page.documentId && results[0].result === page.url;
  } catch {
    return false;
  }
}
