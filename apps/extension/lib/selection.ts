// Reads the selected text, only after the student clicked our menu item.
import { browser } from "wxt/browser";

const READ_TIMEOUT_MS = 2_000;

// Runs inside the page, so it can't use anything defined outside it.
export function selectedTextInPage(): string {
  const field = document.activeElement;
  if (field instanceof HTMLTextAreaElement) {
    return field.value.slice(field.selectionStart, field.selectionEnd);
  }
  return window.getSelection()?.toString() ?? "";
}

/**
 * Chrome's own selectionText can lose line breaks, and some of our rules use them. So we read the
 * selection from the page, and use Chrome's text when the page can't be read (such as a PDF).
 */
export async function readSelection(
  tabId: number,
  frameId: number,
  chromeText: string,
): Promise<string> {
  const timeout = new Promise<string>((resolve) =>
    setTimeout(() => resolve(chromeText), READ_TIMEOUT_MS),
  );
  const fromPage = browser.scripting
    .executeScript({ target: { tabId, frameIds: [frameId] }, func: selectedTextInPage })
    .then((results) => {
      const text = results[0]?.result;
      return text?.trim() ? text : chromeText;
    })
    .catch(() => chromeText);
  return Promise.race([fromPage, timeout]);
}
