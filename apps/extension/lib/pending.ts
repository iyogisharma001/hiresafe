// A menu choice waiting for the side panel to open, in memory only and handed over once.
import type { Choice, TakenText } from "./messages";

export const KEEP_MS = 60_000;

type Waiting = { clickId: string; choice: Promise<Choice> };

export class PendingText {
  private readonly waiting = new Map<number, Waiting>();

  put(windowId: number, clickId: string, choice: Promise<Choice>): void {
    const item = { clickId, choice };
    this.waiting.set(windowId, item);
    // Forget text nobody asked for, for example because the panel didn't open.
    setTimeout(() => this.remove(windowId, item), KEEP_MS);
  }

  async take(windowId: number): Promise<TakenText> {
    const item = this.waiting.get(windowId);
    if (!item) return null;
    const choice = await item.choice;
    // False if someone else took it, or newer text replaced it, while we waited.
    return this.remove(windowId, item) ? { choice, clickId: item.clickId } : null;
  }

  private remove(windowId: number, item: Waiting): boolean {
    return this.waiting.get(windowId) === item && this.waiting.delete(windowId);
  }
}
