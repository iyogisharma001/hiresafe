// Runs one check at a time: send the text, wait for the report, report every step to the panel.
import { ApiError, createCheck, deleteCheck, getCheck } from "./api";
import { hasAcceptedNotice, rememberNoticeAccepted } from "./consent";
import type { Choice } from "./messages";
import { PAGE_MESSAGES, isStillOpen, readPage, type Page, type PageProblem } from "./page";
import {
  POLL_GIVE_UP_MS,
  isFinished,
  nextDelay,
  type CreateCheckResponse,
  type Report,
} from "./shared";

// The API has the final word on length. Checking here first saves a pointless request.
export const MIN_CHARS = 20;
export const MAX_CHARS = 20_000;

/** Where checked text came from. null: selected text. moved: the student has left that page. */
export type From = { host: string; moved: boolean } | null;

export type View =
  | { kind: "idle" }
  | { kind: "reading"; what: Choice["what"] }
  | { kind: "lost" }
  | { kind: "first-use"; text: string }
  | { kind: "cancelled" }
  | { kind: "page-problem"; problem: PageProblem; message: string }
  | { kind: "preview"; text: string; host: string }
  | { kind: "page-changed" }
  | { kind: "loading"; text: string; from: From; message: string }
  | {
      kind: "problem";
      text: string;
      from: From;
      message: string;
      canRetry: boolean;
      retryAt: number | null;
    }
  | {
      kind: "result";
      text: string;
      from: From;
      id: string;
      report: Report;
      deleting: boolean;
      deleteError: string | null;
    }
  | { kind: "deleted" };

const FAILED = "Something went wrong on our side. Please try checking the text again.";
const TIMED_OUT =
  "This is taking longer than expected, so we stopped waiting. Try again to look for the result.";

/** Counts the way the API does. "😀".length is 2 in JavaScript but 1 in Python. */
export function countCharacters(text: string): number {
  return [...text].length;
}

function lengthProblem(text: string): string | null {
  const length = countCharacters(text);
  if (length < MIN_CHARS) return "This is too short to check. Select the full offer message.";
  if (length > MAX_CHARS) {
    return (
      `This is too long to check (${length.toLocaleString("en-IN")} characters). ` +
      `Select at most ${MAX_CHARS.toLocaleString("en-IN")} characters.`
    );
  }
  return null;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class CheckSession {
  private text = "";
  // Holds the deletion token. Kept in memory only, so it is gone when the panel closes.
  private created: CreateCheckResponse | null = null;
  // True only while the first-use notice is on screen.
  private asking = false;
  // The page the current text came from. null for selected text.
  private page: Page | null = null;
  private moved = false;
  // Counts tab changes, to notice one that happens while we are still reading.
  private tabChanges = 0;
  private last: View = { kind: "idle" };
  // Cancelled as soon as something newer starts. A cancelled run can't change the panel.
  private current = new AbortController();

  constructor(private readonly onChange: (view: View) => void) {}

  /** Something was chosen and is on its way from the background script. */
  reading(what: Choice["what"]): void {
    this.show(this.newRun(), { kind: "reading", what });
  }

  /** The chosen text never arrived, for example because Chrome stopped the background script. */
  lost(): void {
    this.show(this.newRun(), { kind: "lost" });
  }

  async start(text: string): Promise<void> {
    const signal = this.newRun();
    this.text = text.trim();
    this.created = null;
    const problem = lengthProblem(this.text);
    if (problem) {
      this.showProblem(signal, problem, { canRetry: false });
      return;
    }
    if (!hasAcceptedNotice()) {
      this.asking = true;
      this.show(signal, { kind: "first-use", text: this.text });
      return;
    }
    await this.send(signal);
  }

  /** Reads the page in this tab and shows a preview. Sends nothing. */
  async checkPage(tabId: number | null): Promise<void> {
    const signal = this.newRun();
    this.show(signal, { kind: "reading", what: "page" });
    const page = await readPage(tabId);
    if (signal.aborted) return;
    if (typeof page === "string") {
      this.show(signal, { kind: "page-problem", problem: page, message: PAGE_MESSAGES[page] });
      return;
    }
    // The student may have moved on while we were reading. Look again until nothing changes.
    let open: boolean;
    let seen: number;
    do {
      seen = this.tabChanges;
      open = await isStillOpen(page);
    } while (open && seen !== this.tabChanges);
    if (signal.aborted) return;
    if (!open) {
      this.show(signal, { kind: "page-changed" });
      return;
    }
    this.page = page;
    this.show(signal, { kind: "preview", text: page.text, host: new URL(page.url).host });
  }

  /** "Check this text" on the preview. text is what the student left in the box. */
  async confirmPage(text: string): Promise<void> {
    const page = this.page;
    if (this.last.kind !== "preview" || !page) return;
    const signal = this.newRun(page);
    this.text = text.trim();
    this.created = null;
    this.showLoading(signal, "Making sure you're still on the same page…");
    const open = await isStillOpen(page);
    if (signal.aborted) return;
    if (!open) {
      this.forgetPage();
      return;
    }
    const problem = lengthProblem(this.text);
    if (problem) this.showProblem(signal, problem, { canRetry: false });
    else await this.send(signal);
  }

  /** A tab was switched, loaded or changed its address. Never leave old text looking current. */
  async tabChanged(): Promise<void> {
    const change = ++this.tabChanges;
    const page = this.page;
    if (!page) return;
    const open = await isStillOpen(page);
    // Something newer happened while we looked, so this answer may be out of date.
    if (change !== this.tabChanges || this.page !== page) return;
    if (this.last.kind === "preview") {
      if (!open) this.forgetPage();
      return;
    }
    // False again when the student comes back to the same page. A reloaded page is a new document.
    if (this.moved === !open) return;
    this.moved = !open;
    if ("from" in this.last) {
      this.show(this.current.signal, { ...this.last, from: this.from() });
    }
  }

  /** "Check this text" on the first-use notice. */
  async accept(): Promise<void> {
    if (!this.asking) return;
    rememberNoticeAccepted();
    await this.send(this.newRun());
  }

  /** "Cancel" on the first-use notice or the preview. Forgets the text. */
  cancel(): void {
    if (!this.asking && this.last.kind !== "preview") return;
    this.text = "";
    this.show(this.newRun(), { kind: "cancelled" });
  }

  /** Asks again for a check we already sent; sends the text only if there is no check yet. */
  async retry(): Promise<void> {
    const signal = this.newRun(this.page);
    if (this.created) await this.poll(signal, this.created);
    else await this.send(signal);
  }

  async delete(): Promise<void> {
    if (!this.created || this.last.kind !== "result") return;
    const signal = this.current.signal;
    this.show(signal, { ...this.last, deleting: true, deleteError: null });
    try {
      await deleteCheck(this.created.id, this.created.deletion_token);
    } catch (err) {
      // 404: it is already gone, which is what the student wanted.
      if (!(err instanceof ApiError && err.status === 404)) {
        const deleteError = err instanceof ApiError ? err.message : FAILED;
        if (this.last.kind === "result") {
          this.show(signal, { ...this.last, deleting: false, deleteError });
        }
        return;
      }
    }
    if (signal.aborted) return;
    this.created = null;
    this.show(signal, { kind: "deleted" });
  }

  /** Stop everything, because the panel is closing. */
  close(): void {
    this.current.abort();
  }

  private newRun(page: Page | null = null): AbortSignal {
    this.current.abort();
    this.current = new AbortController();
    this.asking = false;
    if (this.page !== page) this.moved = false;
    this.page = page;
    return this.current.signal;
  }

  private show(signal: AbortSignal, view: View): void {
    if (signal.aborted) return;
    this.last = view;
    this.onChange(view);
  }

  private from(): From {
    return this.page && { host: new URL(this.page.url).host, moved: this.moved };
  }

  private forgetPage(): void {
    this.text = "";
    this.show(this.newRun(), { kind: "page-changed" });
  }

  private showLoading(signal: AbortSignal, message: string): void {
    this.show(signal, { kind: "loading", text: this.text, from: this.from(), message });
  }

  private showProblem(
    signal: AbortSignal,
    message: string,
    { canRetry = true, retryAt = null }: { canRetry?: boolean; retryAt?: number | null } = {},
  ): void {
    this.show(signal, {
      kind: "problem",
      text: this.text,
      from: this.from(),
      message,
      canRetry,
      retryAt,
    });
  }

  private async send(signal: AbortSignal): Promise<void> {
    this.showLoading(signal, "Sending the text to HireSafe…");
    let created: CreateCheckResponse;
    try {
      created = await createCheck(this.text, signal);
    } catch (err) {
      const known = err instanceof ApiError ? err : new ApiError(0, FAILED);
      this.showProblem(signal, known.message, { retryAt: known.retryAt });
      return;
    }
    if (signal.aborted) return;
    this.created = created;
    await this.poll(signal, created);
  }

  private async poll(signal: AbortSignal, { id }: CreateCheckResponse): Promise<void> {
    const giveUpAt = Date.now() + POLL_GIVE_UP_MS;
    this.showLoading(signal, "Checking the text. This usually takes a few seconds.");
    for (let attempt = 0; ; attempt++) {
      let giveUpMessage = TIMED_OUT;
      try {
        const check = await getCheck(id, signal);
        if (signal.aborted) return;
        if (isFinished(check.status)) {
          if (check.status === "failed" || !check.report) {
            this.created = null;
            this.showProblem(signal, FAILED);
            return;
          }
          this.show(signal, {
            kind: "result",
            text: this.text,
            from: this.from(),
            id,
            report: check.report,
            deleting: false,
            deleteError: null,
          });
          return;
        }
        this.showLoading(signal, "Checking the text. This usually takes a few seconds.");
      } catch (err) {
        if (signal.aborted) return;
        if (!(err instanceof ApiError)) {
          this.showProblem(signal, FAILED);
          return;
        }
        if (err.status !== 0) {
          // The check no longer exists, so trying again must send the text again.
          if (err.status === 404) this.created = null;
          this.showProblem(signal, err.message, { retryAt: err.retryAt });
          return;
        }
        // A short network drop: keep asking until the time limit.
        giveUpMessage = err.message;
        this.showLoading(signal, "We can't reach HireSafe right now. Trying again…");
      }
      const delay = nextDelay(attempt);
      if (Date.now() + delay > giveUpAt) {
        this.showProblem(signal, giveUpMessage);
        return;
      }
      await sleep(delay);
      if (signal.aborted) return;
    }
  }
}
