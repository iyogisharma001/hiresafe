// Polling with backoff: 1s, 1.5s, 2.25s ... capped at 5s, giving up after 2 minutes.
export const POLL_START_MS = 1000;
export const POLL_MAX_MS = 5000;
export const POLL_GIVE_UP_MS = 120_000;

export function nextDelay(attempt: number): number {
  return Math.min(POLL_START_MS * 1.5 ** attempt, POLL_MAX_MS);
}

export function isFinished(status: string): boolean {
  return status === "complete" || status === "partial" || status === "failed";
}
