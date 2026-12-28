// Messages between the background script and the side panel.
import { browser } from "wxt/browser";

/** Background to panel: a student chose text in this window. Contains no text. */
export type TextReady = { type: "text-ready"; windowId: number; clickId: string };
/** Panel to background: give me the text chosen in this window. */
export type TakeText = { type: "take-text"; windowId: number };
/** The answer. null means there is no text, or it was lost. */
export type TakenText = { text: string; clickId: string } | null;

function hasType(message: unknown, type: string): boolean {
  return typeof message === "object" && message !== null && "type" in message && message.type === type;
}

export function isTextReady(message: unknown): message is TextReady {
  return hasType(message, "text-ready");
}

export function isTakeText(message: unknown): message is TakeText {
  return hasType(message, "take-text");
}

export const TAKE_TIMEOUT_MS = 5_000;

/** Ask for the chosen text. Any failure or a long silence counts as "no text". */
export async function takeText(windowId: number): Promise<TakenText> {
  const message: TakeText = { type: "take-text", windowId };
  const silence = new Promise<null>((resolve) => setTimeout(() => resolve(null), TAKE_TIMEOUT_MS));
  try {
    const reply = browser.runtime.sendMessage(message) as Promise<TakenText | undefined>;
    return (await Promise.race([reply, silence])) ?? null;
  } catch {
    return null;
  }
}
