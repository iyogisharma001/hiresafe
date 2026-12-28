import { useEffect, useState } from "react";
import { describeWait } from "../lib/wait";
import type { View } from "../lib/session";

type Props = { view: Extract<View, { kind: "problem" }>; onRetry: () => void };

export function Problem({ view, onRetry }: Props) {
  const { message, canRetry, retryAt } = view;
  const [now, setNow] = useState(() => Date.now());
  const waitMs = retryAt === null ? 0 : retryAt - now;
  const waiting = waitMs > 0;

  // Look at the clock every second, so the button also works after the laptop was asleep.
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [waiting]);

  return (
    <section>
      <div role="alert">
        <h2>We couldn&apos;t check this</h2>
        <p>{message}</p>
      </div>
      {waiting && <p>You can try again in about {describeWait(waitMs)}.</p>}
      {canRetry && (
        <div className="buttons">
          <button type="button" onClick={onRetry} disabled={waiting}>
            Try again
          </button>
        </div>
      )}
    </section>
  );
}
