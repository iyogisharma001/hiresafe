// Runs one check at a time: send the text, wait for the report, report every step to the panel.
import { ApiError, createCheck, deleteCheck, getCheck } from "./api";
import { hasAcceptedNotice, rememberNoticeAccepted } from "./consent";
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

export type View =
  | { kind: "idle" }
  | { kind: "reading" }
  | { kind: "lost" }
  | { kind: "first-use"; text: string }
  | { kind: "cancelled" }
  | { kind: "loading"; text: string; message: string }
  | {
      kind: "problem";
      text: string;
      message: string;
      canRetry: boolean;
      retryAt: number | null;
    }
  | {
      kind: "result";
      text: string;
      id: string;
      report: Report;
      deleting: boolean;
      deleteError: string | null;
    }
  | { kind: "deleted" };

const FAILED = "Something went wrong on our side. Please try checking the text again.";
const TIMED_OUT =
  "This is taking longer than expected, so we stopped waiting. Try again to look for the result.";

function lengthProblem(text: string): string | null {
  // Count characters the way the API does. "😀".length is 2 in JavaScript but 1 in Python.
  const length = [...text].length;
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
  // Cancelled as soon as something newer starts. A cancelled run can't change the panel.
  private current = new AbortController();

  constructor(private readonly onChange: (view: View) => void) {}

  /** New text was chosen and is on its way from the background script. */
  reading(): void {
    this.show(this.newRun(), { kind: "reading" });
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

  /** "Check this text" on the first-use notice. */
  async accept(): Promise<void> {
    if (!this.asking) return;
    rememberNoticeAccepted();
    await this.send(this.newRun());
  }

  /** "Cancel" on the first-use notice. Forgets the text. */
  cancel(): void {
    if (!this.asking) return;
    this.text = "";
    this.show(this.newRun(), { kind: "cancelled" });
  }

  /** Asks again for a check we already sent; sends the text only if there is no check yet. */
  async retry(): Promise<void> {
    const signal = this.newRun();
    if (this.created) await this.poll(signal, this.created);
    else await this.send(signal);
  }

  async delete(view: Extract<View, { kind: "result" }>): Promise<void> {
    if (!this.created) return;
    const signal = this.current.signal;
    this.show(signal, { ...view, deleting: true, deleteError: null });
    try {
      await deleteCheck(this.created.id, this.created.deletion_token);
    } catch (err) {
      // 404: it is already gone, which is what the student wanted.
      if (!(err instanceof ApiError && err.status === 404)) {
        const deleteError = err instanceof ApiError ? err.message : FAILED;
        this.show(signal, { ...view, deleting: false, deleteError });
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

  private newRun(): AbortSignal {
    this.current.abort();
    this.current = new AbortController();
    this.asking = false;
    return this.current.signal;
  }

  private show(signal: AbortSignal, view: View): void {
    if (!signal.aborted) this.onChange(view);
  }

  private showLoading(signal: AbortSignal, message: string): void {
    this.show(signal, { kind: "loading", text: this.text, message });
  }

  private showProblem(
    signal: AbortSignal,
    message: string,
    { canRetry = true, retryAt = null }: { canRetry?: boolean; retryAt?: number | null } = {},
  ): void {
    this.show(signal, { kind: "problem", text: this.text, message, canRetry, retryAt });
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
